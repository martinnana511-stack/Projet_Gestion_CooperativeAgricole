from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, F
from coop.models.emprunts import Emprunt
from coop.models.ventes import LigneVenteGroupee
from coop.models.exploitation import Production


def extraire_alertes_impayes():
    """
    ANALYSE FINANCIÈRE : Détecte les emprunts en souffrance (créances critiques).
    Un impayé = Date d'échéance dépassée ET (Dette Totale - Montant Remboursé) > 0.
    """
    date_du_jour = timezone.now().date()
    
    # Récupération de tous les emprunts actifs dont la date limite est franchie
    emprunts_en_retard = Emprunt.objects.filter(
        statut='EN_COURS',
        date_limite_remboursement__lt=date_du_jour
    ).select_related('membre', 'produit')

    liste_alertes = []
    total_creances_souffrance = Decimal('0')

    for emprunt in emprunts_en_retard:
        # Calcul du montant restant dû
        total_du_emprunt = emprunt.quantite * emprunt.prix_unitaire_emprunt
        reste_a_payer = total_du_emprunt - emprunt.montant_rembourse

        if reste_a_payer > 0:
            total_creances_souffrance += reste_a_payer
            liste_alertes.append({
                'id_emprunt': emprunt.id,
                'membre': f"{emprunt.membre.nom} {emprunt.membre.prenom}",
                'telephone': emprunt.membre.telephone,
                'produit': emprunt.produit.nom,
                'reste_a_payer': reste_a_payer,
                'date_limite': emprunt.date_limite_remboursement,
                'jours_de_retard': (date_du_jour - emprunt.date_limite_remboursement).days  # ← CORRIGÉ
            })

    return {
        'nombre_impayes_critiques': len(liste_alertes),
        'montant_total_en_retard': total_creances_souffrance,
        'details': liste_alertes
    }


def obtenir_bilan_comptable_coop(campagne_id):
    """
    RAPPORT DE PERFORMANCE : Calcule les indicateurs globaux d'une campagne
    pour le tableau de bord stratégique du DG.
    """
    # 1. Total des volumes de récoltes collectés
    total_collecte = Production.objects.filter(campagne_id=campagne_id).aggregate(
        total=Sum('quantite')
    )['total'] or Decimal('0')

    # 2. Chiffre d'affaires total généré par les ventes groupées
    total_ventes = LigneVenteGroupee.objects.filter(
        vente_groupee__campagne_id=campagne_id
    ).aggregate(
        total=Sum(F('quantite_totale_vendue') * F('prix_unitaire_vente'))
    )['total'] or Decimal('0')

    # 3. Évaluation des dettes globales des membres (en cours et non soldées)
    emprunts_actifs = Emprunt.objects.filter(statut='EN_COURS')
    total_dettes_membres = Decimal('0')
    
    for emprunt in emprunts_actifs:
        total_dettes_membres += (emprunt.quantite * emprunt.prix_unitaire_emprunt) - emprunt.montant_rembourse

    return {
        'volume_total_collecte': total_collecte,
        'chiffre_affaires_ventes': total_ventes,
        'creances_membres_actives': total_dettes_membres,
        'date_generation': timezone.now()
    }