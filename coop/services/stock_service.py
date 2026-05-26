from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from coop.models.exploitation import MouvementStock, Produit
from coop.models.finance import Achat
from coop.services.compta_service import resume_financier, creer_transaction


# ============================================================
# CALCUL DU STOCK
# ============================================================

def stock_disponible(produit, entrepot=None):
    """
    Calcule le stock réel disponible d'un produit :
    Stock = Somme des ENTREE - Somme des SORTIE dans MouvementStock.

    Si un entrepôt est précisé, le calcul se limite à cet entrepôt.
    Sinon, le calcul est global (tous entrepôts confondus).

    Utilisé par verifier_stock, obtenir_alertes_stock et les dashboards.
    """
    entrees = MouvementStock.objects.filter(produit=produit, type_mouvement='ENTREE')
    sorties = MouvementStock.objects.filter(produit=produit, type_mouvement='SORTIE')

    if entrepot:
        entrees = entrees.filter(entrepot=entrepot)
        sorties = sorties.filter(entrepot=entrepot)

    total_entrees = entrees.aggregate(total=Sum('quantite'))['total'] or Decimal('0')
    total_sorties = sorties.aggregate(total=Sum('quantite'))['total'] or Decimal('0')

    return total_entrees - total_sorties


def verifier_stock(produit, entrepot, quantite_demandee):
    """
    Vérifie que le stock disponible est suffisant pour la quantité demandée.
    Lève une ValidationError claire si ce n'est pas le cas.

    Appelé automatiquement par creer_mouvement avant toute SORTIE.
    Peut aussi être appelé directement dans une vue pour une vérification préalable.
    """
    disponible = stock_disponible(produit, entrepot)
    if quantite_demandee > disponible:
        raise ValidationError(
            f"Stock insuffisant pour '{produit.nom}' dans '{entrepot.nom}'. "
            f"Disponible : {disponible} {produit.unite_mesure}, "
            f"Demandé : {quantite_demandee} {produit.unite_mesure}."
        )


def obtenir_alertes_stock():
    """
    Retourne la liste des produits actifs dont le stock est en rupture ou critique.
    Un produit est critique si son stock disponible <= seuil_alerte défini sur le produit.

    Utilisé par le dashboard gestionnaire et le dashboard DG.
    """
    alertes = []
    for produit in Produit.objects.filter(actif=True):
        dispo = stock_disponible(produit)
        seuil = getattr(produit, 'seuil_alerte', Decimal('0'))

        if dispo <= seuil:
            statut = 'RUPTURE' if dispo <= 0 else 'CRITIQUE'
            alertes.append({
                'produit': produit,
                'disponible': dispo,
                'seuil_alerte': seuil,
                'statut': statut
            })
    return alertes


# ============================================================
# MOUVEMENT DE STOCK
# ============================================================

def creer_mouvement(produit, entrepot, type_mouvement, motif, quantite,
                    date_mouvement, membre=None, commentaire=''):
    """
    Enregistre un mouvement physique de stock (ENTREE ou SORTIE).

    Pour une SORTIE : vérifie d'abord que le stock est suffisant.
    Si insuffisant, lève une ValidationError et rien n'est créé.

    Appelé par :
    - octroyer_emprunt      → SORTIE d'intrant (EMPRUNT_MEMBRE)
    - effectuer_vente_groupee → SORTIE de récolte (VENTE_GROUPEE)
    - valider_et_payer_achat  → ENTREE d'intrant (ACHAT_FOURNISSEUR)
    - ajouter_production (vue) → ENTREE de récolte (DEPOT_RECOLTE)
    """
    if quantite <= 0:
        raise ValidationError(
            "La quantité d'un mouvement de stock doit être strictement positive."
        )

    if type_mouvement == 'SORTIE':
        # Blocage absolu si le stock est insuffisant
        verifier_stock(produit, entrepot, quantite)

    return MouvementStock.objects.create(
        produit=produit,
        entrepot=entrepot,
        type_mouvement=type_mouvement,
        motif=motif,
        quantite=quantite,
        membre=membre,
        date_mouvement=date_mouvement,
        commentaire=commentaire
    )


# ============================================================
# VALIDATION D'UN ACHAT (ACTION DU TRÉSORIER)
# ============================================================

@transaction.atomic
def valider_et_payer_achat(achat_id):
    """
    Valide un achat d'intrants créé par le gestionnaire.
    Déclenchée par le trésorier après vérification de la facture fournisseur.

    ORDRE DES OPÉRATIONS (tout ou rien grâce à @transaction.atomic) :
    1. Vérification que l'achat est bien en statut ENREGISTRE (pas déjà traité).
    2. Vérification que la caisse a les fonds suffisants.
    3. FLUX PHYSIQUE : entrée des marchandises dans l'entrepôt.
    4. FLUX FINANCIER : écriture d'une DEPENSE dans le grand livre.
    5. Passage de l'achat en statut VALIDE.

    Si une étape échoue, tout est annulé (rollback automatique).
    """
    achat = Achat.objects.get(id=achat_id)

    # CORRIGÉ : le statut initial s'appelle 'ENREGISTRE', pas 'BROUILLON'
    if achat.statut != 'ENREGISTRE':
        raise ValidationError("Cet achat a déjà été validé ou n'est pas dans l'état correct.")

    # CORRIGÉ : la property s'appelle montant_total, pas montant_total_achat
    montant_facture = achat.montant_total

    # Vérification de la trésorerie avant décaissement
    bilan = resume_financier()
    if bilan['solde'] < montant_facture:
        raise ValidationError(
            f"Fonds insuffisants en caisse. "
            f"Solde : {bilan['solde']} FCFA, Facture : {montant_facture} FCFA."
        )

    # Flux physique : entrée des marchandises dans l'entrepôt de destination
    creer_mouvement(
        produit=achat.produit,
        entrepot=achat.entrepot,
        type_mouvement='ENTREE',
        motif='ACHAT_FOURNISSEUR',
        quantite=achat.quantite,
        date_mouvement=achat.date_achat,
        commentaire=f"Réception fournisseur : {achat.fournisseur}. Facture N°{achat.numero_facture_fournisseur}"
    )

    # Flux financier : sortie d'argent de la caisse
    transaction= creer_transaction(
        type_transaction='DEPENSE',
        categorie='ACHAT',
        montant=montant_facture,
        description=(
            f"Règlement fournisseur {achat.fournisseur} — "
            f"Achat N°{achat.id} — Facture {achat.numero_facture_fournisseur}"
        ),
        date_transaction=achat.date_achat,
        achat=achat,  # ← LIEN VERS L'ACHAT
        fournisseur_nom=achat.fournisseur,
        fournisseur_contact=achat.telephone_fournisseur
    )

    achat.transaction = transaction # on lit la transaction à l'achat
    achat.statut = 'VALIDE'
    achat.save()

    return achat