from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from coop.models.emprunts import Emprunt
from coop.services.stock_service import creer_mouvement
from coop.services.membre_service import peut_emprunter


# ============================================================
# OCTROI D'EMPRUNT
# ============================================================

def octroyer_emprunt(membre, produit, entrepot, quantite, prix_unitaire, date_echeance):
    """
    Octroie un emprunt d'intrant à un membre.

    RÈGLES MÉTIER vérifiées:
    Le membre doit être éligible (cotisation à jour, moins de 2 emprunts actifs)
       — délégué à peut_emprunter() dans membre_service.
    Le stock de l'entrepôt doit être suffisant
       — délégué à creer_mouvement() dans stock_service.

    Si tout est valide, deux choses se passent dans une transaction atomique :
    - Un Emprunt est créé avec statut EN_COURS.
    - Une sortie physique est enregistrée dans MouvementStock (motif EMPRUNT_MEMBRE).

    Si le stock est insuffisant, creer_mouvement lève une ValidationError
    et la transaction entière est annulée (pas d'emprunt créé).
    """
    # Vérification d'éligibilité avant d'entrer dans la transaction
    eligible, message_erreur = peut_emprunter(membre)
    if not eligible:
        raise ValidationError(message_erreur)

    with transaction.atomic():
        emprunt = Emprunt.objects.create(
            membre=membre,
            produit=produit,
            quantite=quantite,
            prix_unitaire_emprunt=prix_unitaire,
            montant_rembourse=Decimal('0'),
            date_emprunt=timezone.now().date(),
            date_limite_remboursement=date_echeance,
            statut='EN_COURS'
        )

        # Sortie physique de l'entrepôt d'intrants
        # Si le stock est insuffisant, ValidationError est levée ici et tout est annulé
        creer_mouvement(
            produit=produit,
            entrepot=entrepot,
            type_mouvement='SORTIE',
            motif='EMPRUNT_MEMBRE',
            quantite=quantite,
            date_mouvement=timezone.now().date(),
            membre=membre,
            commentaire=f"Sortie intrant pour l'emprunt N°{emprunt.id}"
        )

    return emprunt


# ============================================================
# REMBOURSEMENT FIFO
# ============================================================

def rembourser_emprunts_membre(membre, montant_max, vente_groupee):
    """
    Impute une enveloppe d'argent sur les emprunts EN_COURS d'un membre,
    en commençant par le plus ancien (logique FIFO — premier emprunté, premier remboursé).

    Cette fonction est appelée automatiquement par effectuer_vente_groupee dans vente_service,
    au moment de la répartition des revenus de vente.

    Paramètres :
    - membre        : le membre à qui on impute le remboursement
    - montant_max   : l'enveloppe disponible (revenu net après commission)
    - vente_groupee : la vente qui génère ce remboursement (pour une traçabilité future)

    Retourne le montant total effectivement remboursé (peut être < montant_max
    si les dettes sont inférieures à l'enveloppe disponible).
    """
    # Tri FIFO : on solde d'abord l'emprunt le plus ancien
    emprunts = Emprunt.objects.filter(membre=membre,statut='EN_COURS').order_by('date_emprunt')  
    montant_restant = montant_max
    total_rembourse = Decimal('0')

    for emprunt in emprunts:
        if montant_restant <= 0:
            break

        # Ce qu'il reste à payer sur cet emprunt précis
        total_du = emprunt.quantite * emprunt.prix_unitaire_emprunt
        reste_a_payer = total_du - emprunt.montant_rembourse

        if reste_a_payer <= montant_restant:
            # L'enveloppe couvre entièrement cet emprunt : on le solde
            montant_restant -= reste_a_payer
            total_rembourse += reste_a_payer

            emprunt.montant_rembourse = total_du
            emprunt.statut = 'REMBOURSE'
            emprunt.save()
        else:
            # Remboursement partiel : on épuise l'enveloppe sur cet emprunt
            emprunt.montant_rembourse += montant_restant
            total_rembourse += montant_restant
            montant_restant = Decimal('0')
            emprunt.save()

    return total_rembourse