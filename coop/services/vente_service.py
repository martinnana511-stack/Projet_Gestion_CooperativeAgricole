from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from coop.models.ventes import VenteGroupee, LigneVenteGroupee, RepartitionMembre
from coop.models.exploitation import Production, Entrepot
from coop.models.finance import Transaction
from coop.models.configuration import ParametreCoop  # CORRIGÉ : n'est pas dans finance.py

from coop.services.emprunt_service import rembourser_emprunts_membre
from coop.services.stock_service import creer_mouvement


# ============================================================
# CALCUL DE RÉPARTITION (PURE, SANS ÉCRITURE EN BASE)
# ============================================================

def calculer_repartition_ligne(ligne_vente, productions_campagne, taux_commission):
    """
    Calcule la répartition théorique des revenus pour une ligne de produit.
    Ne fait aucune écriture en base — retourne uniquement une liste de dicts.

    Règle de calcul pour chaque membre producteur :
    - prorata         = quantité produite membre / quantité totale produite
    - montant_brut    = montant total de la ligne × prorata
    - commission      = montant_brut × taux_commission / 100
    - montant_net     = montant_brut - commission (avant déduction des emprunts)

    Retourne une liste vide si aucune production n'existe pour ce produit.
    """
    resultats = []
    total_productions = (
        productions_campagne.aggregate(total=Sum('quantite'))['total'] or Decimal('0')
    )

    if total_productions == 0:
        return resultats

    for production in productions_campagne:
        prorata = production.quantite / total_productions
        montant_brut = ligne_vente.montant_total_ligne * prorata
        commission = montant_brut * (taux_commission / Decimal('100'))
        montant_apres_commission = montant_brut - commission

        resultats.append({
            'membre': production.membre,
            'quantite_apportee': production.quantite,
            'montant_brut': montant_brut,
            'commission_coop': commission,
            'montant_apres_commission': montant_apres_commission,
        })

    return resultats


# ============================================================
# RÉALISATION D'UNE VENTE GROUPÉE (ACTION DU TRÉSORIER)
# ============================================================

@transaction.atomic
def effectuer_vente_groupee(vente_groupee_id):
    """
    Réalise une vente groupée : déclenche la répartition ligne par ligne,
    les remboursements d'emprunts FIFO, les sorties de stock et les écritures comptables.

    Peut être appelée uniquement sur une vente en statut BROUILLON.
    Tout ou rien : si une erreur survient sur une ligne, toute la vente est annulée.

    ORDRE DES OPÉRATIONS PAR LIGNE DE PRODUIT :
    1. Nettoyage des répartitions existantes sur la ligne (sécurité recalcul).
    2. Récupération des productions du produit sur la campagne.
    3. Calcul du prorata par membre.
    4. Déduction des emprunts EN_COURS du membre (FIFO).
    5. Création de la RepartitionMembre (liée à la ligne, pas à la vente).
    6. Sortie physique de l'entrepôt des récoltes.
    7. Écriture comptable RECETTE dans le grand livre.
    8. Passage de la ligne en statut REPARTIE.

    En fin de boucle : passage de la VenteGroupee en REALISE.
    """
    vente_groupee = VenteGroupee.objects.get(id=vente_groupee_id)

    if vente_groupee.statut != 'BROUILLON':
        raise ValidationError("Cette vente groupée est déjà clôturée ou traitée.")

    # Récupération du taux de commission (singleton ParametreCoop)
    parametre = ParametreCoop.get()
    taux_commission = parametre.taux_commission

    # Entrepôt des récoltes — utilisé pour les sorties physiques
    entrepot_recolte = Entrepot.objects.filter(type_entrepot='RECOLTES', actif=True).first()
    if not entrepot_recolte:
        raise ValidationError(
            "Aucun entrepôt de récoltes actif trouvé. "
            "Veuillez en créer un avant de réaliser une vente."
        )

    for ligne in vente_groupee.lignes.all():

        # CORRIGÉ : nettoyage via ligne.repartitions, pas vente_groupee.repartitions
        # (related_name 'repartitions' est maintenant sur LigneVenteGroupee)
        ligne.repartitions.all().delete()

        # Productions enregistrées pour ce produit sur cette campagne
        productions = Production.objects.filter(
            campagne=vente_groupee.campagne,
            produit=ligne.produit
        ).select_related('membre')

        if not productions.exists():
            # Pas de production pour ce produit sur cette campagne : on passe
            continue

        repartitions = calculer_repartition_ligne(ligne, productions, taux_commission)

        for rep in repartitions:
            # Déduction FIFO des emprunts d'intrants en cours du membre
            montant_rembourse = rembourser_emprunts_membre(
                rep['membre'],
                rep['montant_apres_commission'],
                vente_groupee
            )

            # Le membre reçoit son revenu net après remboursement de ses dettes
            montant_net_final = rep['montant_apres_commission'] - montant_rembourse

            # CORRIGÉ : RepartitionMembre liée à ligne_vente, champ produit supprimé
            RepartitionMembre.objects.create(
                ligne_vente=ligne,
                membre=rep['membre'],
                quantite_apportee=rep['quantite_apportee'],
                montant_brut=rep['montant_brut'],
                montant_commission=rep['commission_coop'],
                montant_net=montant_net_final
            )

            # Sortie physique : la quantité vendue quitte l'entrepôt des récoltes
            creer_mouvement(
                produit=ligne.produit,
                entrepot=entrepot_recolte,
                type_mouvement='SORTIE',
                motif='VENTE_GROUPEE',
                quantite=rep['quantite_apportee'],
                date_mouvement=vente_groupee.date_vente,
                membre=rep['membre']
            )

        # Écriture comptable : recette globale de cette ligne dans le grand livre
        Transaction.objects.create(
            type_transaction='RECETTE',
            categorie='VENTE_GROUPEE',
            montant=ligne.montant_total_ligne,
            description=(
                f"Vente groupée N°{vente_groupee.id} — {ligne.produit.nom} — "
                f"Acheteur : {vente_groupee.acheteur}"
            ),
            date_transaction=vente_groupee.date_vente,
            vente_groupee=vente_groupee,
            client_nom=vente_groupee.acheteur,  # ← NOM DU CLIENT
            client_contact=vente_groupee.telephone_acheteur 
        )

        # La ligne est marquée REPARTIE : elle ne peut plus être recalculée
        ligne.statut = 'REPARTIE'
        ligne.save()

    # Toutes les lignes traitées : la vente est définitivement réalisée
    vente_groupee.statut = 'REALISE'
    vente_groupee.save()

    return vente_groupee