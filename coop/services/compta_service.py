from decimal import Decimal
from django.db.models import Sum
from django.utils import timezone

from coop.models.finance import Transaction
from coop.models.membres import Cotisation, Membre
from coop.models.ventes import DividendeAnnuel


# ============================================================
# GRAND LIVRE DE CAISSE
# ============================================================
def creer_transaction(type_transaction, categorie, montant, description, date_transaction,
                      vente_groupee=None, achat=None,
                      client_nom='', client_contact='',
                      fournisseur_nom='', fournisseur_contact=''):
    """
    Crée une écriture comptable dans le grand livre de caisse.
    
    NOTE: Les paramètres vente_groupee, achat, client_nom, client_contact,
    fournisseur_nom, fournisseur_contact sont conservés pour compatibilité
    avec d'éventuels appels existants, mais ne sont PAS stockés car le modèle
    Transaction ne possède pas ces champs.
    """
    return Transaction.objects.create(
        type_transaction=type_transaction,
        categorie=categorie,
        montant=montant,
        description=description,
        date_transaction=date_transaction,
    )
def resume_financier(date_debut=None, date_fin=None):
    """
    Retourne un résumé financier global : recettes, dépenses, solde net.
    Utilisé par le dashboard trésorier et par valider_et_payer_achat
    pour vérifier que la caisse est suffisante avant tout décaissement.
    """
    qs = Transaction.objects.all()

    if date_debut:
        qs = qs.filter(date_transaction__gte=date_debut)
    if date_fin:
        qs = qs.filter(date_transaction__lte=date_fin)

    recettes = qs.filter(type_transaction='RECETTE').aggregate(
        total=Sum('montant')
    )['total'] or Decimal('0')

    depenses = qs.filter(type_transaction='DEPENSE').aggregate(
        total=Sum('montant')
    )['total'] or Decimal('0')

    return {
        'recettes': recettes,
        'depenses': depenses,
        'solde': recettes - depenses
    }


def resume_par_categorie(date_debut=None, date_fin=None):
    """
    Retourne les totaux agrégés par catégorie de transaction.
    Utile pour le rapport comptable détaillé du trésorier.
    """
    qs = Transaction.objects.all()

    if date_debut:
        qs = qs.filter(date_transaction__gte=date_debut)
    if date_fin:
        qs = qs.filter(date_transaction__lte=date_fin)

    return (
        qs.values('categorie', 'type_transaction')
        .annotate(total=Sum('montant'))
        .order_by('type_transaction', 'categorie')
    )


# ============================================================
# DIVIDENDES ANNUELS
# ============================================================

def calculer_benefice_net(exercice):
    """
    Calcule le bénéfice net de la coopérative sur un exercice (une année).
    Bénéfice net = Total recettes - Total dépenses sur l'année.
    Retourne un dict avec le détail et le bénéfice net (peut être négatif).
    """
    transactions = Transaction.objects.filter(
        date_transaction__year=int(exercice)
    )

    total_recettes = transactions.filter(
        type_transaction='RECETTE'
    ).aggregate(total=Sum('montant'))['total'] or Decimal('0')

    total_depenses = transactions.filter(
        type_transaction='DEPENSE'
    ).aggregate(total=Sum('montant'))['total'] or Decimal('0')

    return {
        'recettes': total_recettes,
        'depenses': total_depenses,
        'benefice_net': total_recettes - total_depenses,
        'exercice': exercice
    }


def calculer_total_cotisations_exercice(exercice):
    """
    Calcule la somme de toutes les cotisations versées sur l'exercice.
    Sert de base de répartition proportionnelle pour les dividendes.
    """
    return Cotisation.objects.filter(
        date_paiement__year=int(exercice)
    ).aggregate(total=Sum('montant'))['total'] or Decimal('0')


def calculer_dividendes_annuels(exercice, pourcentage_reversement=50):
    """
    Calcule et enregistre les dividendes annuels pour tous les membres cotisants.

    RÈGLE MÉTIER :
    - Le dividende est une prime sur le bénéfice net de la coop.
    - Seuls les membres ayant cotisé dans l'année sont éligibles.
    - Le dividende est proportionnel au montant cotisé par chaque membre.
    - Si l'exercice est déficitaire, aucun dividende n'est distribué.

    Retourne un dict résumant l'opération (succès ou échec avec message).
    """
    bilan = calculer_benefice_net(exercice)
    benefice_net = bilan['benefice_net']

    # Pas de dividende si l'année est déficitaire
    if benefice_net <= 0:
        return {
            'success': False,
            'message': (
                f"Exercice {exercice} déficitaire ({benefice_net} FCFA). "
                "Pas de dividendes distribués."
            ),
            'benefice_net': benefice_net
        }

    # Enveloppe globale à distribuer (ex: 50% du bénéfice net)
    enveloppe_bonus = benefice_net * Decimal(pourcentage_reversement) / Decimal('100')

    total_cotisations = calculer_total_cotisations_exercice(exercice)

    if total_cotisations == 0:
        return {
            'success': False,
            'message': f"Aucune cotisation enregistrée pour l'exercice {exercice}.",
            'benefice_net': benefice_net,
            'enveloppe_bonus': enveloppe_bonus
        }

    # Membres ayant cotisé au moins une fois dans l'année
    membres_cotisants = Membre.objects.filter(
        statut='VALIDE',
        actif=True,
        cotisations__date_paiement__year=int(exercice)
    ).distinct()

    dividendes_crees = []
    total_distribue = Decimal('0')

    for membre in membres_cotisants:
        cotisation_membre = Cotisation.objects.filter(
            membre=membre,
            date_paiement__year=int(exercice)
        ).aggregate(total=Sum('montant'))['total'] or Decimal('0')

        if cotisation_membre == 0:
            continue

        # Dividende proportionnel : part du membre dans les cotisations totales
        dividende = enveloppe_bonus * (cotisation_membre / total_cotisations)
        total_distribue += dividende

        # update_or_create évite les doublons si on recalcule pour le même exercice
        DividendeAnnuel.objects.update_or_create(
            membre=membre,
            exercice=exercice,
            defaults={
                'montant_capital_detenu': cotisation_membre,
                'montant_dividende': dividende,
                'date_distribution': timezone.now().date()
            }
        )

        dividendes_crees.append({
            'membre': f"{membre.nom} {membre.prenom}",
            'cotisation': cotisation_membre,
            'dividende': dividende
        })

    return {
        'success': True,
        'message': (
            f"Dividendes calculés pour l'exercice {exercice}. "
            f"Total distribué : {total_distribue:,.0f} FCFA"
        ),
        'exercice': exercice,
        'benefice_net': benefice_net,
        'pourcentage_reversement': pourcentage_reversement,
        'enveloppe_bonus': enveloppe_bonus,
        'total_cotisations': total_cotisations,
        'total_distribue': total_distribue,
        'nombre_membres': len(dividendes_crees),
        'details': dividendes_crees
    }


def get_dividendes_par_exercice(exercice=None):
    """
    Récupère tous les dividendes enregistrés, filtrés optionnellement par exercice.
    Utilisé par le dashboard trésorier pour afficher l'historique des distributions.
    """
    qs = DividendeAnnuel.objects.select_related('membre').order_by(
        '-exercice', '-montant_dividende'
    )
    if exercice:
        qs = qs.filter(exercice=exercice)
    return qs


def get_exercices_disponibles():
    """
    Retourne la liste des années pour lesquelles des dividendes ont été calculés.
    Utilisé pour alimenter un filtre par exercice dans les vues trésorier.
    """
    return list(
        DividendeAnnuel.objects.values_list('exercice', flat=True)
        .distinct()
        .order_by('-exercice')
    )