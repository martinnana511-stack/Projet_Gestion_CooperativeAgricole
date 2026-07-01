from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal
from datetime import datetime

from coop.models.membres import Membre, Cotisation
from coop.models.exploitation import Entrepot, Produit, Campagne, Production, MouvementStock
from coop.models.emprunts import Emprunt, RemboursementEmprunt
from coop.models.ventes import VenteGroupee, RepartitionMembre, DividendeAnnuel, LigneVenteGroupee
from coop.models.finance import Achat, Transaction
from coop.models.configuration import ParametreCoop

from coop.services.membre_service import (
    valider_membre, rejeter_membre, get_dette_membre,
    modifier_profil_membre, resilier_adhesion_membre
)
from coop.services.stock_service import stock_disponible, obtenir_alertes_stock, creer_mouvement,valider_et_payer_achat
from coop.services.emprunt_service import octroyer_emprunt
from coop.services.vente_service import effectuer_vente_groupee
from coop.services.compta_service import (
    creer_transaction, resume_financier, calculer_benefice_net,
    calculer_dividendes_annuels, get_dividendes_par_exercice, get_exercices_disponibles
)
from coop.reports.queries import obtenir_bilan_comptable_coop, extraire_alertes_impayes
from .forms import MembreForm
from coop.reports.pdf_service import generer_pdf

# ============================================================
# UTILITAIRE INTERNE : vérification de rôle
# ============================================================

def _get_role(user):
    """
    Retourne le rôle du personnel connecté ou None.
    Un agriculteur (Membre) n'a pas de profil → retourne None.
    Évite les RelatedObjectDoesNotExist sur toutes les vues.
    """
    if hasattr(user, 'profil') and user.profil:
        return user.profil.role
    return None


# ============================================================
# ESPACE PUBLIC
# ============================================================

def accueil_public(request):
    """Page d'accueil publique avec quelques indicateurs généraux"""
    context = {
        'nb_membres': Membre.objects.filter(statut='VALIDE', actif=True).count(),
        'nb_produits': Produit.objects.filter(actif=True, type_produit='RECOLTE').count(),
        'total_recoltes': Production.objects.aggregate(total=Sum('quantite'))['total'] or Decimal('0'),
        'produits_highlight': Produit.objects.filter(actif=True, type_produit='RECOLTE')[:4],
    }
    return render(request, 'coop/public/accueil.html', context)


def produits_public(request):
    produits = Produit.objects.filter(type_produit='RECOLTE', actif=True)
    return render(request, 'coop/public/produits.html', {'produits': produits})


def inscription_public(request):
    """Formulaire de candidature à l'adhésion — accessible sans connexion."""
    if request.method == 'POST':
        form = MembreForm(request.POST)
        if form.is_valid():
            membre = form.save(commit=False)
            membre.statut = 'EN_ATTENTE'
            membre.save()
            messages.success(request, "Votre candidature a été envoyée avec succès !")
            return redirect('coop:accueil_public')
        else:
            messages.error(request, "Veuillez corriger les erreurs ci-dessous.")
    else:
        form = MembreForm()
    return render(request, 'coop/public/inscription.html', {'form': form})


# ============================================================
# DASHBOARDS
# ============================================================

@login_required
def dashboard_admin(request):
    """Dashboard réservé au DG."""
    if _get_role(request.user) != 'DG':
        messages.error(request, "Accès réservé à la Direction Générale.")
        return redirect('coop:accueil_public')

    campagne_active = Campagne.objects.filter(actif=True).first()
    campagne_id = campagne_active.id if campagne_active else None

    exercices_dividendes = []
    for ex in get_exercices_disponibles():
        dividendes_ex = get_dividendes_par_exercice(ex)
        total_ex = dividendes_ex.aggregate(
            total=Sum('montant_dividende')
        )['total'] or Decimal('0')
        exercices_dividendes.append({
            'exercice': ex,
            'total_distribue': total_ex,
            'nb_membres': dividendes_ex.count()
        })

    annee_courante = str(timezone.now().year)

    context = {
        'nb_membres': Membre.objects.filter(statut='VALIDE', actif=True).count(),
        'nb_attentes': Membre.objects.filter(statut='EN_ATTENTE').count(),
        'candidatures_attente': Membre.objects.filter(statut='EN_ATTENTE'),
        'nb_produits': Produit.objects.filter(actif=True).count(),
        'alertes_stock': obtenir_alertes_stock(),
        'resume_finance': resume_financier(),
        'compta_coop_campagne': obtenir_bilan_comptable_coop(campagne_id=campagne_id) if campagne_id else {},
        'exercices_dividendes': exercices_dividendes,
        'annee_courante': annee_courante,
        'annee_deja_cloturee': DividendeAnnuel.objects.filter(exercice=annee_courante).exists(),
    }
    return render(request, 'coop/dashboards/admin.html', context)


@login_required
def dashboard_tresorier(request):
    """Dashboard réservé au Trésorier."""
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Accès réservé au Trésorier.")
        return redirect('coop:accueil_public')

    context = {
        'cotisations_impayees': Cotisation.objects.filter(statut='EN_RETARD').count(),
        'transactions_recentes': Transaction.objects.order_by('-date_transaction')[:10],
        'resume_finance': resume_financier(),
        'alertes_impayes': extraire_alertes_impayes(),
    }
    return render(request, 'coop/dashboards/tresorier.html', context)


@login_required
def dashboard_gestionnaire(request):
    """Dashboard réservé au Gestionnaire de stock."""
    if _get_role(request.user) != 'GESTIONNAIRE':
        messages.error(request, "Accès réservé au Gestionnaire de Stock.")
        return redirect('coop:accueil_public')

    context = {
        'alertes_stock': obtenir_alertes_stock(),
        'mouvements_recents': MouvementStock.objects.order_by('-date_mouvement')[:10],
    }
    return render(request, 'coop/dashboards/gestionnaire.html', context)


@login_required
def dashboard_membre(request):
    """Dashboard réservé au membre agriculteur connecté."""
    membre = get_object_or_404(Membre, user=request.user)
    context = {
        'membre': membre,
        'dette': get_dette_membre(membre),
        'mes_productions': Production.objects.filter(membre=membre).order_by('-date_production')[:10],
        'mes_emprunts': Emprunt.objects.filter(membre=membre).order_by('-date_emprunt'),
        'mes_cotisations': Cotisation.objects.filter(membre=membre).order_by('-date_paiement')[:5],
        # on filtre via ligne_vente__vente_groupee
        'mes_repartitions': RepartitionMembre.objects.filter(membre=membre).select_related('ligne_vente__produit').order_by('-date_calcul')[:5],
        'mes_dividendes': DividendeAnnuel.objects.filter(membre=membre).order_by('-exercice')
    }
    return render(request, 'coop/dashboards/membre.html', context)

# ============================================================
# MEMBRES — réservé DG
# ============================================================

@login_required
def liste_membres(request):
    """Liste des membres filtrée par statut. Réservée au DG."""
    if _get_role(request.user) != 'DG':
        messages.error(request, "Accès réservé à la Direction Générale.")
        return redirect('coop:accueil_public')

    statut_filter = request.GET.get('statut', '')

    if statut_filter == 'EN_ATTENTE':
        membres = Membre.objects.filter(statut='EN_ATTENTE').order_by('nom')
    elif statut_filter == 'REJETE':
        membres = Membre.objects.filter(statut='REJETE').order_by('nom')
    else:
        membres = Membre.objects.filter(
            statut='VALIDE', actif=True, is_deleted=False
        ).order_by('nom')

    return render(request, 'coop/membres/liste.html', {
        'membres': membres,
        'statut_filter': statut_filter
    })


@login_required
def detail_membre(request, pk):
    """Détail d'un membre avec ses cotisations, productions, emprunts et dette."""
    if _get_role(request.user) != 'DG':
        messages.error(request, "Accès réservé à la Direction Générale.")
        return redirect('coop:accueil_public')

    membre = get_object_or_404(Membre, pk=pk)
    context = {
        'membre': membre,
        'cotisations': Cotisation.objects.filter(membre=membre).order_by('-date_paiement'),
        'productions': Production.objects.filter(membre=membre).order_by('-date_production'),
        'emprunts': Emprunt.objects.filter(membre=membre).order_by('-date_emprunt'),
        'dette': get_dette_membre(membre),
    }
    return render(request, 'coop/membres/detail.html', context)


@login_required
def valider_candidat(request, pk):
    """Valide une candidature et crée le compte utilisateur. DG uniquement."""
    if _get_role(request.user) != 'DG':
        messages.error(request, "Seul le DG peut valider les candidatures.")
        return redirect('coop:liste_membres')

    try:
        membre, mot_de_passe = valider_membre(pk)
        messages.success(
            request,
            f"{membre} a été validé. "
            f"Mot de passe temporaire : {mot_de_passe} (à communiquer au membre)"
        )
    except ValidationError as e:
        messages.error(request, str(e))

    return redirect('coop:liste_membres')


@login_required
def rejeter_candidat(request, pk):
    """Rejette une candidature. DG uniquement."""
    if _get_role(request.user) != 'DG':
        messages.error(request, "Seul le DG peut rejeter les candidatures.")
        return redirect('coop:liste_membres')

    try:
        membre = rejeter_membre(pk)
        messages.success(request, f"{membre} a été rejeté.")
    except ValidationError as e:
        messages.error(request, str(e))

    return redirect('coop:liste_membres')


@login_required
def retrait_membre(request, pk):
    """
    Résilie l'adhésion d'un membre.
    Accessible au DG (pour n'importe quel membre) et au membre lui-même.
    Bloqué si le membre a encore une dette active.
    """
    role = _get_role(request.user)

    # Un agriculteur ne peut résilier que son propre compte
    if role is None:
        membre_connecte = get_object_or_404(Membre, user=request.user)
        if membre_connecte.pk != pk:
            messages.error(request, "Vous ne pouvez résilier que votre propre adhésion.")
            return redirect('coop:dashboard_membre')

    try:
        resilier_adhesion_membre(pk)
        messages.success(request, "L'adhésion a été résiliée avec succès.")
    except ValidationError as e:
        messages.error(request, str(e))

    if role is None:
        return redirect('coop:accueil_public')
    return redirect('coop:liste_membres')


@login_required
def editer_profil_agriculteur(request):
    """Permet à un membre agriculteur de modifier son téléphone et son adresse."""
    membre = get_object_or_404(Membre, user=request.user)

    if request.method == 'POST':
        donnees = {
            'telephone': request.POST.get('telephone'),
            'adresse': request.POST.get('adresse')
        }
        modifier_profil_membre(membre.id, donnees)
        messages.success(request, "Votre profil a été mis à jour.")
        return redirect('coop:dashboard_membre')

    return render(request, 'coop/membres/edit_profil.html', {'membre': membre})


# ============================================================
# COTISATIONS — réservé Trésorier
# ============================================================
@login_required
def liste_cotisations(request):
    """Liste toutes les cotisations avec résumé statistique."""
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Accès réservé au Trésorier.")
        return redirect('coop:accueil_public')

    cotisations = Cotisation.objects.select_related('membre').order_by('-date_paiement')
    
    # Calcul des statistiques
    total_collecte = cotisations.aggregate(total=Sum('montant'))['total'] or Decimal('0')
    cotisations_payees = cotisations.filter(statut='A_JOUR').count()
    cotisations_impayees = cotisations.filter(statut='EN_RETARD').count()
    
    context = {
        'cotisations': cotisations,
        'total_collecte': total_collecte,
        'cotisations_payees': cotisations_payees,
        'cotisations_impayees': cotisations_impayees,
    }
    return render(request, 'coop/cotisations/liste.html', context)

@login_required
def ajouter_cotisation(request):
    """
    Enregistre une cotisation et génère automatiquement
    la Transaction RECETTE correspondante.
    Cette partie est réservée au Trésorier.
    """
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Accès réservé au Trésorier.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        membre_id = request.POST.get('membre_id')
        membre = get_object_or_404(Membre, id=membre_id, statut='VALIDE', actif=True)

        try:
            date_paiement = request.POST.get('date_paiement')
            montant = Decimal(request.POST.get('montant'))

            cotisation = Cotisation.objects.create(
                membre=membre,
                montant=montant,
                periode=request.POST.get('periode'),
                mode_paiement=request.POST.get('mode_paiement', 'Espèce'),
                statut='A_JOUR',
                date_paiement=date_paiement
            )

            # Ecriture comptable automatique : le trésorier ne saisit pas la transaction manuellement
            creer_transaction(
                type_transaction='RECETTE',
                categorie='COTISATION',
                montant=cotisation.montant,
                description=f"Cotisation {membre} — {cotisation.periode}",
                date_transaction=cotisation.date_paiement
            )
            messages.success(request, "Cotisation enregistrée avec succès.")
            return redirect('coop:liste_cotisations')

        except (ValueError, TypeError):
            messages.error(request, "Montant invalide.")

    membres = Membre.objects.filter(statut='VALIDE', actif=True)
    return render(request, 'coop/cotisations/form.html', {'membres': membres})


# ============================================================
# PRODUITS & ENTREPÔTS — réservé Gestionnaire et DG
# ============================================================

@login_required
def liste_produits(request):
    """Liste les produits actifs avec leur stock global calculé."""
    role = _get_role(request.user)
    if role not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    produits = Produit.objects.filter(actif=True)
    for p in produits:
        p.stock_global = stock_disponible(p)
    return render(request, 'coop/exploitation/liste_produits.html', {'produits': produits})


@login_required
def ajouter_produit(request):
    role = _get_role(request.user)
    if role not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        nom = request.POST.get('nom', '').strip()
        type_produit = request.POST.get('type_produit', '').strip()
        unite_mesure = request.POST.get('unite_mesure', 'kg').strip()
        seuil_alerte = request.POST.get('seuil_alerte', 0)
        
        if not nom:
            messages.error(request, "Le nom du produit est obligatoire.")
            return redirect('coop:ajouter_produit')
        
        if not type_produit:
            messages.error(request, "Le type de produit est obligatoire.")
            return redirect('coop:ajouter_produit')
        
        try:
            seuil_alerte = int(seuil_alerte)
        except ValueError:
            seuil_alerte = 0
        
        Produit.objects.create(
            nom=nom,
            type_produit=type_produit,
            unite_mesure=unite_mesure or 'kg',
            seuil_alerte=seuil_alerte,
            actif=request.POST.get('actif') == 'on'
        )
        messages.success(request, "Produit ajouté avec succès.")
        return redirect('coop:liste_produits')
    
    return render(request, 'coop/exploitation/form_produit.html')

@login_required
def desactiver_produit(request, pk):
    if _get_role(request.user) not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:liste_produits')
    
    produit = get_object_or_404(Produit, pk=pk)
    
    # On vérifie si le stock est à zéro
    stock = stock_disponible(produit)
    if stock > 0:
        messages.error(request, f"Impossible de désactiver {produit.nom}. Stock restant : {stock} {produit.unite_mesure}.")
        return redirect('coop:liste_produits')
    
    produit.actif = False
    produit.save()
    messages.success(request, f"Produit {produit.nom} désactivé.")
    return redirect('coop:liste_produits')

@login_required
def modifier_produit(request, pk):
    """Modifier un produit (nom, type, unité, seuil, actif)"""
    if _get_role(request.user) not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:liste_produits')
    
    produit = get_object_or_404(Produit, pk=pk)
    
    if request.method == 'POST':
        nom = request.POST.get('nom', '').strip()
        type_produit = request.POST.get('type_produit', '').strip()
        unite_mesure = request.POST.get('unite_mesure', 'kg').strip()
        seuil_alerte = request.POST.get('seuil_alerte', 0)
        actif = request.POST.get('actif') == 'on'
        
        if not nom:
            messages.error(request, "Le nom du produit est obligatoire.")
            return redirect('coop:modifier_produit', pk=pk)
        
        try:
            seuil_alerte = int(seuil_alerte)
        except ValueError:
            seuil_alerte = 0
        
        produit.nom = nom
        produit.type_produit = type_produit
        produit.unite_mesure = unite_mesure
        produit.seuil_alerte = seuil_alerte
        produit.actif = actif
        produit.save()
        
        messages.success(request, f"Produit {produit.nom} modifié avec succès.")
        return redirect('coop:liste_produits')
    
    return render(request, 'coop/exploitation/form_modifier_produit.html', {'produit': produit})

@login_required
def liste_entrepots(request):
    """Liste tous les entrepôts. Réservé au Gestionnaire et au DG."""
    role = _get_role(request.user)
    if role not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    entrepots = Entrepot.objects.all()
    return render(request, 'coop/exploitation/liste_entrepots.html', {'entrepots': entrepots})


@login_required
def ajouter_entrepot(request):
    """Ajoute un entrepôt. Réservé au Gestionnaire et au DG."""
    role = _get_role(request.user)
    if role not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        Entrepot.objects.create(
            nom=request.POST.get('nom'),
            lieu=request.POST.get('lieu'),
            type_entrepot=request.POST.get('type_entrepot'),
            actif=request.POST.get('actif') == 'on'
        )
        messages.success(request, "Entrepôt ajouté avec succès.")
        return redirect('coop:liste_entrepots')

    return render(request, 'coop/exploitation/form_entrepot.html')

@login_required
def stock_par_entrepot(request, pk):
    """Affiche les produits dans un entrepôt spécifique."""
    if _get_role(request.user) not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')
    
    entrepot = get_object_or_404(Entrepot, pk=pk)
    
    # On récupère tous les produits avec leur stock dans cet entrepôt
    produits = Produit.objects.filter(actif=True)
    stocks = []
    for produit in produits:
        stock = stock_disponible(produit, entrepot)
        if stock > 0 or True:  # Afficher même si stock = 0
            stocks.append({
                'produit': produit,
                'quantite': stock,
                'unite': produit.unite_mesure
            })
    
    context = {
        'entrepot': entrepot,
        'stocks': stocks,
    }
    return render(request, 'coop/exploitation/stock_entrepot.html', context)

# ============================================================
# MOUVEMENTS DE STOCK — réservé Gestionnaire
# ============================================================

@login_required
def liste_mouvements(request):
    """Liste les mouvements de stock récents. Réservé au Gestionnaire et au DG."""
    role = _get_role(request.user)
    if role not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    mouvements = MouvementStock.objects.select_related(
        'produit', 'entrepot'
    ).order_by('-date_mouvement')
    return render(request, 'coop/exploitation/liste_mouvements.html', {'mouvements': mouvements})


# ============================================================
# PRODUCTIONS — réservé Gestionnaire
# ============================================================

@login_required
def liste_productions(request):
    """Liste toutes les productions enregistrées."""
    role = _get_role(request.user)
    if role not in ['DG', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    productions = Production.objects.select_related(
        'membre', 'produit', 'campagne'
    ).order_by('-date_production')
    return render(request, 'coop/productions/liste.html', {'productions': productions})


@login_required
def ajouter_production(request):
    """
    Enregistre la récolte déposée par un membre et génère
    automatiquement l'entrée stock dans l'entrepôt des récoltes.
    Réservé au Gestionnaire.
    """
    if _get_role(request.user) != 'GESTIONNAIRE':
        messages.error(request, "Accès réservé au Gestionnaire de Stock.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        membre = get_object_or_404(Membre, id=request.POST.get('membre_id'))
        produit = get_object_or_404(Produit, id=request.POST.get('produit_id'))
        campagne = get_object_or_404(Campagne, id=request.POST.get('campagne_id'))

        try:
            quantite = Decimal(request.POST.get('quantite'))
            date_production = request.POST.get('date_production')

            production = Production.objects.create(
                membre=membre,
                produit=produit,
                campagne=campagne,
                quantite=quantite,
                date_production=date_production
            )

            # Entrée automatique dans l'entrepôt des récoltes
            entrepot = Entrepot.objects.filter(type_entrepot='RECOLTES', actif=True).first()
            if entrepot:
                creer_mouvement(
                    produit=produit,
                    entrepot=entrepot,
                    type_mouvement='ENTREE',
                    motif='DEPOT_RECOLTE',
                    quantite=production.quantite,
                    date_mouvement=production.date_production,
                    membre=membre
                )
            else:
                messages.warning(
                    request,
                    "Production enregistrée mais aucun entrepôt de récoltes actif trouvé. "
                    "Le mouvement de stock n'a pas été créé."
                )

            messages.success(request, "Production enregistrée avec succès.")
            return redirect('coop:liste_productions')

        except (ValueError, TypeError):
            messages.error(request, "Quantité invalide.")

    context = {
        'membres': Membre.objects.filter(statut='VALIDE', actif=True),
        'produits': Produit.objects.filter(type_produit='RECOLTE', actif=True),
        'campagnes': Campagne.objects.filter(actif=True),
    }
    return render(request, 'coop/productions/form.html', context)


# ============================================================
# EMPRUNTS — octroi DG, remboursement Trésorier
# ============================================================

@login_required
def liste_emprunts(request):
    """Liste tous les emprunts. Accessible au DG et au Trésorier."""
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    emprunts = Emprunt.objects.select_related('membre', 'produit').all()
    return render(request, 'coop/emprunts/liste.html', {'emprunts': emprunts})


@login_required
def ajouter_emprunt(request):
    """
    Octroie un emprunt d'intrant à un membre.
    La vérification d'éligibilité et la sortie de stock sont gérées
    entièrement par octroyer_emprunt() dans emprunt_service.
    Réservé au DG.
    """
    if _get_role(request.user) != 'DG':
        messages.error(request, "Seul le DG peut octroyer des emprunts.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        membre = get_object_or_404(Membre, id=request.POST.get('membre_id'))
        produit = get_object_or_404(Produit, id=request.POST.get('produit_id'))

        entrepot = Entrepot.objects.filter(type_entrepot='INTRANTS', actif=True).first()
        if not entrepot:
            messages.error(request, "Aucun entrepôt d'intrants actif trouvé.")
            return redirect('coop:liste_emprunts')

        try:
            # Echéance par défaut : 6 mois
            date_echeance = timezone.now().date() + timezone.timedelta(days=180)

            octroyer_emprunt(
                membre=membre,
                produit=produit,
                entrepot=entrepot,
                quantite=Decimal(request.POST.get('quantite')),
                prix_unitaire = Decimal(request.POST.get('prix_unitaire')),
                date_echeance=date_echeance
            )
            messages.success(request, f"Emprunt octroyé avec succès à {membre}.")
        except ValidationError as e:
            messages.error(request, str(e))
        except (ValueError, TypeError):
            messages.error(request, "Quantité invalide.")

        return redirect('coop:liste_emprunts')

    context = {
        'membres': Membre.objects.filter(statut='VALIDE', actif=True),
        'produits': Produit.objects.filter(
            type_produit__in=['INTRANTS', 'MATERIEL'], actif=True
        ),
    }
    return render(request, 'coop/emprunts/form.html', context)


@login_required
def rembourser_emprunt(request, emprunt_id):
    """
    Enregistre un remboursement manuel sur un emprunt existant.
    Crée un RemboursementEmprunt pour l'historique et met à jour
    montant_rembourse sur l'Emprunt. Réservé au Trésorier.
    """
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Accès réservé au Trésorier.")
        return redirect('coop:accueil_public')

    emprunt = get_object_or_404(Emprunt, id=emprunt_id)

    if emprunt.statut == 'REMBOURSE':
        messages.warning(request, "Cet emprunt est déjà entièrement remboursé.")
        return redirect('coop:liste_emprunts')

    if request.method == 'POST':
        try:
            montant = Decimal(request.POST.get('montant'))
            date_remboursement = request.POST.get('date_remboursement')

            if montant <= 0:
                messages.error(request, "Le montant doit être supérieur à zéro.")
                return redirect('coop:rembourser_emprunt', emprunt_id=emprunt.id)

            if montant > emprunt.reste_a_payer:
                messages.error(
                    request,
                    f"Le montant ne peut pas dépasser le reste à payer "
                    f"({emprunt.reste_a_payer} FCFA)."
                )
                return redirect('coop:rembourser_emprunt', emprunt_id=emprunt.id)

            # Historique du remboursement
            RemboursementEmprunt.objects.create(
                emprunt=emprunt,
                montant_rembourse=montant,
                date_remboursement=date_remboursement
            )

            # Mise à jour du solde de l'emprunt
            emprunt.montant_rembourse += montant
            if emprunt.montant_rembourse >= emprunt.total_du:
                emprunt.statut = 'REMBOURSE'
            emprunt.save()

            messages.success(request, f"Remboursement de {montant} FCFA enregistré.")
            return redirect('coop:liste_emprunts')

        except (ValueError, TypeError):
            messages.error(request, "Montant invalide.")

    return render(request, 'coop/emprunts/rembourser.html', {
        'emprunt': emprunt,
        'reste_a_payer': emprunt.reste_a_payer
    })


# ============================================================
# VENTES GROUPÉES — préparation Gestionnaire, réalisation Trésorier
# ============================================================

@login_required
def liste_ventes(request):
    """Liste de toutes les ventes groupées. Section accessible au DG, Trésorier et Gestionnaire."""
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    ventes = VenteGroupee.objects.select_related('campagne').order_by('-date_vente')
    return render(request, 'coop/ventes/liste.html', {'ventes': ventes})

@login_required
def creer_vente(request):
    """
    Crée une VenteGroupee en statut BROUILLON avec ses lignes produits.
    Réservé au Gestionnaire.
    """
    if _get_role(request.user) != 'GESTIONNAIRE':
        messages.error(request, "Accès réservé au Gestionnaire de Stock.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        campagne = get_object_or_404(Campagne, id=request.POST.get('campagne_id'))
        
        # Créer la vente
        vente = VenteGroupee.objects.create(
            campagne=campagne,
            acheteur=request.POST.get('acheteur'),
            date_vente=request.POST.get('date_vente'),
            telephone_acheteur=request.POST.get('telephone_acheteur', ''),
            statut='BROUILLON'
        )
        
        # On ajoute les produits
        produits_ids = request.POST.getlist('produits')
        quantites = request.POST.getlist('quantites')
        prix = request.POST.getlist('prix')
        
        for i, produit_id in enumerate(produits_ids):
            if produit_id and quantites[i] and prix[i]:
                produit = get_object_or_404(Produit, id=produit_id)
                LigneVenteGroupee.objects.create(
                    vente_groupee=vente,
                    produit=produit,
                    quantite_totale_vendue=Decimal(quantites[i]),
                    prix_unitaire_vente=Decimal(prix[i]),
                    statut='EN_ATTENTE'
                )
        
        messages.success(request, f"Vente groupée N°{vente.id} créée avec {len(produits_ids)} produit(s).")
        return redirect('coop:detail_vente', pk=vente.pk)  # ← detail (pas detail_vente)

    context = {
        'campagnes': Campagne.objects.filter(actif=True),
        'produits': Produit.objects.filter(type_produit='RECOLTE', actif=True),
    }
    return render(request, 'coop/ventes/form.html', context)

@login_required
def detail_vente(request, pk):
    """
    Détail d'une vente groupée avec ses lignes et répartitions.
    Les répartitions sont maintenant liées aux lignes (nouveau modèle).
    """
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    vente = get_object_or_404(VenteGroupee, pk=pk)
    lignes = vente.lignes.select_related('produit').all()

    # On fait la répartition en fonction des membres concernés
    repartitions = RepartitionMembre.objects.filter(
        ligne_vente__vente_groupee=vente
    ).select_related('membre', 'ligne_vente__produit').order_by('membre__nom')

    context = {
        'vente': vente,
        'lignes': lignes,
        'repartitions': repartitions,
        'produits': Produit.objects.filter(type_produit='RECOLTE', actif=True),
    }
    return render(request, 'coop/ventes/detail.html', context)


@login_required
def realiser_vente(request, pk):
    """
    Déclenche la réalisation d'une vente groupée :
    répartition, remboursements FIFO, sorties stock, écritures comptables.
    Réservé au Trésorier — c'est lui qui confirme que l'argent est rentré.
    """
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Seul le Trésorier peut réaliser une vente groupée.")
        return redirect('coop:liste_ventes')

    try:
        vente = effectuer_vente_groupee(pk)
        messages.success(
            request,
            f"Vente groupée N°{vente.id} réalisée avec succès. "
            "Répartitions et écritures comptables générées."
        )
    except ValidationError as e:
        messages.error(request, str(e))

    return redirect('coop:detail_vente', pk=pk)

@login_required
def ajouter_ligne_vente(request, vente_id):
    """
    Ajoute une ligne de produit à une vente groupée en BROUILLON.
    Réservé au Gestionnaire.
    """
    if _get_role(request.user) != 'GESTIONNAIRE':
        messages.error(request, "Accès réservé au Gestionnaire.")
        return redirect('coop:liste_ventes')
    
    vente = get_object_or_404(VenteGroupee, id=vente_id)
    
    if vente.statut != 'BROUILLON':
        messages.error(request, "Impossible d'ajouter des produits à une vente déjà réalisée.")
        return redirect('coop:detail_vente', pk=vente.id)
    
    if request.method == 'POST':
        produit = get_object_or_404(Produit, id=request.POST.get('produit_id'))
        quantite = Decimal(request.POST.get('quantite'))
        prix_unitaire = Decimal(request.POST.get('prix_unitaire'))
        
        LigneVenteGroupee.objects.create(
            vente_groupee=vente,
            produit=produit,
            quantite_totale_vendue=quantite,
            prix_unitaire_vente=prix_unitaire,
            statut='EN_ATTENTE'
        )
        messages.success(request, f"Produit {produit.nom} ajouté à la vente.")
    
    return redirect('coop:detail_vente', pk=vente.id)

# ============================================================
# FINANCE — réservé Trésorier
# ============================================================

@login_required
def liste_transactions(request):
    """Liste toutes les transactions avec le résumé financier."""
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    transactions = Transaction.objects.order_by('-date_transaction')
    resume = resume_financier()
    return render(request, 'coop/finance/liste.html', {
        'transactions': transactions,
        'resume': resume
    })


@login_required
def ajouter_transaction(request):
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Accès réservé au Trésorier.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        try:
            montant_str = request.POST.get('montant', '').strip()
            montant_str = montant_str.replace(' ', '').replace(',', '.')
            montant = Decimal(montant_str)
            
            if montant <= 0:
                raise ValueError("Montant négatif")
            
            creer_transaction(
                type_transaction=request.POST.get('type_transaction'),
                categorie=request.POST.get('categorie'),
                montant=montant,
                description=request.POST.get('description', ''),
                date_transaction=request.POST.get('date_transaction'),
            )
            messages.success(request, "Transaction ajoutée avec succès.")
            return redirect('coop:liste_transactions')

        except Exception as e:  # capture de toutes les exceptions
            messages.error(request, f"ERREUR: {type(e).__name__} - {e}")  # affichage de l'erreur
            return redirect('coop:ajouter_transaction')
    
    return render(request, 'coop/finance/form.html')

# ============================================================
# ACHATS — création Gestionnaire, validation Trésorier
# ============================================================

@login_required
def liste_achats(request):
    """Liste tous les achats. Accessible au DG, Gestionnaire et Trésorier."""
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    achats = Achat.objects.select_related('produit').order_by('-date_achat')
    return render(request, 'coop/finance/liste_achats.html', {'achats': achats})


@login_required
def ajouter_achat(request):
    """
    Crée un ordre d'achat en statut ENREGISTRE.
    Le trésorier le validera ensuite via valider_achat.
    Réservé au Gestionnaire.
    """
    if _get_role(request.user) != 'GESTIONNAIRE':
        messages.error(request, "Accès réservé au Gestionnaire de Stock.")
        return redirect('coop:accueil_public')

    if request.method == 'POST':
        produit = get_object_or_404(Produit, id=request.POST.get('produit_id'))
        entrepot = get_object_or_404(Entrepot, id=request.POST.get('entrepot_id'))

        try:
            Achat.objects.create(
                produit=produit,
                entrepot=entrepot,
                quantite=Decimal(request.POST.get('quantite')),
                prix_unitaire=Decimal(request.POST.get('prix_unitaire')),
                fournisseur=request.POST.get('fournisseur'),
                telephone_fournisseur=request.POST.get('telephone_fournisseur', ''),
                numero_facture_fournisseur=request.POST.get('numero_facture', ''),
                date_achat=request.POST.get('date_achat'),
                statut='ENREGISTRE'
            )
            messages.success(request, "Ordre d'achat enregistré. En attente de validation par le Trésorier.")
            return redirect('coop:liste_achats')

        except (ValueError, TypeError):
            messages.error(request, "Quantité ou prix invalide.")

    context = {
        'produits': Produit.objects.filter(
            type_produit__in=['INTRANTS', 'MATERIEL'], actif=True
        ),
        'entrepots': Entrepot.objects.filter(type_entrepot='INTRANTS', actif=True),
    }
    return render(request, 'coop/finance/form_achat.html', context)


@login_required
def valider_achat(request, achat_id):
    """
    Valide un ordre d'achat : vérifie la trésorerie, génère l'entrée stock
    et l'écriture DEPENSE. Réservé au Trésorier.
    """

    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Seul le Trésorier peut valider les achats.")
        return redirect('coop:liste_achats')

    try:
        achat = valider_et_payer_achat(achat_id)
        messages.success(
            request,
            f"Achat N°{achat.id} validé. Stock mis à jour et dépense enregistrée."
        )
    except ValidationError as e:
        messages.error(request, str(e))

    return redirect('coop:liste_achats')


# ============================================================
# DIVIDENDES — réservé Trésorier et DG
# ============================================================

@login_required
def cloturer_exercice(request):
    """
    On Calcule et enregistre les dividendes annuelles pour tous les membres cotisants. On
    génère aussi la transaction  correspondante.
    Réservé au Trésorier.
    """
    if _get_role(request.user) != 'DG':
        messages.error(request, "Accès réservé au Directeur.")
        return redirect('coop:dashboard_admin')

    annee_courante = str(timezone.now().year)

    if request.method == 'POST':
        exercice = request.POST.get('exercice', annee_courante)
        pourcentage = int(request.POST.get('pourcentage', 50))

        if DividendeAnnuel.objects.filter(exercice=exercice).exists():
            messages.warning(
                request,
                f"Les dividendes pour l'exercice {exercice} ont déjà été calculés."
            )
        else:
            resultat = calculer_dividendes_annuels(exercice, pourcentage)

            if resultat['success']:
                creer_transaction(
                    type_transaction='DEPENSE',
                    categorie='AUTRE',
                    montant=resultat['total_distribue'],
                    description=f"Distribution dividendes annuels — Exercice {exercice}",
                    date_transaction=timezone.now().date()
                )
                messages.success(request, resultat['message'])
            else:
                messages.error(request, resultat['message'])

        return redirect('coop:liste_dividendes')

    bilan = calculer_benefice_net(annee_courante)
    context = {
        'exercice_courant': annee_courante,
        'bilan': bilan,
        'dividendes_existants': get_exercices_disponibles(),
    }
    return render(request, 'coop/finance/cloture_exercice.html', context)


@login_required
def liste_dividendes(request):
    """Liste les dividendes filtrés par exercice. Réservé au DG et au Trésorier."""
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    exercice_filter = request.GET.get('exercice', '')
    dividendes = get_dividendes_par_exercice(exercice_filter if exercice_filter else None)
    exercices_disponibles = get_exercices_disponibles()

    context = {
        'dividendes': dividendes,
        'exercice_selectionne': exercice_filter,
        'exercices_disponibles': exercices_disponibles,
        'total_distribue': dividendes.aggregate(
            total=Sum('montant_dividende')
        )['total'] or Decimal('0'),
        'role': role,
    }
    return render(request, 'coop/finance/liste_dividendes.html', context)


@login_required
def supprimer_dividendes_exercice(request, exercice):
    """Cette fonction supprime toutes les dividendes d'un exercice. Réservé au Trésorier."""
    if _get_role(request.user) != 'TRESORIER':
        messages.error(request, "Action réservée au Trésorier.")
        return redirect('coop:liste_dividendes')

    if request.method == 'POST':
        count, _ = DividendeAnnuel.objects.filter(exercice=exercice).delete()
        messages.success(request, f"{count} dividendes supprimés pour l'exercice {exercice}.")
    else:
        messages.error(request, "Requête invalide.")

    return redirect('coop:liste_dividendes')

# =================================================
#   FACTURES
# =================================================
@login_required
def generer_facture_vente(request, pk):
    """
    Géneration du PDF de la facture de vente pour l'acheteur.
    Accessible au Trésorier et au DG.
    La vente doit être en statut REALISE — on ne facture pas un brouillon.
    """
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    vente = get_object_or_404(VenteGroupee, pk=pk, statut='REALISE')
    lignes = vente.lignes.select_related('produit').all()
    coop = ParametreCoop.get()

    # Calcul du total général de toutes lignes confondues
    total_general = sum(ligne.montant_total_ligne for ligne in lignes)

    context = {
        'vente': vente,
        'lignes': lignes,
        'coop': coop,
        'total_general': total_general,
        'nom_fichier': f"facture_vente_{vente.id}",
    }
    return generer_pdf('coop/pdf/facture_vente.html', context)


@login_required
def generer_bon_achat(request, achat_id):
    """
    Géneration du PDF du bon de réception fournisseur.
    Accessible au Trésorier et au Gestionnaire.
    L'achat doit être validé — on ne génère pas de bon pour un ordre non traité.
    """
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER', 'GESTIONNAIRE']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')

    achat = get_object_or_404(Achat, id=achat_id, statut='VALIDE')
    coop = ParametreCoop.get()

    context = {
        'achat': achat,
        'coop': coop,
        'nom_fichier': f"bon_achat_{achat.id}",
    }
    return generer_pdf('coop/pdf/bon_achat.html', context)

# ============================================================
# RAPPORT FINANCIER PDF
# ============================================================

@login_required
def generer_rapport_financier(request):
    role = _get_role(request.user)
    if role not in ['DG', 'TRESORIER']:
        messages.error(request, "Accès non autorisé.")
        return redirect('coop:accueil_public')
    
    date_debut = request.GET.get('date_debut', '')
    date_fin = request.GET.get('date_fin', '')
    
    transactions = Transaction.objects.order_by('-date_transaction')
    
    if date_debut:
        transactions = transactions.filter(date_transaction__gte=date_debut)
    if date_fin:
        transactions = transactions.filter(date_transaction__lte=date_fin)
    
    # Calcul du résumé
    recettes = transactions.filter(type_transaction='RECETTE').aggregate(total=Sum('montant'))['total'] or Decimal('0')
    depenses = transactions.filter(type_transaction='DEPENSE').aggregate(total=Sum('montant'))['total'] or Decimal('0')
    recettes_par_categorie = transactions.filter(type_transaction='RECETTE').values('categorie').annotate(total=Sum('montant')).order_by('-total')
    depenses_par_categorie = transactions.filter(type_transaction='DEPENSE').values('categorie').annotate(total=Sum('montant')).order_by('-total')
    
    resume = {
        'recettes': recettes,
        'depenses': depenses,
        'solde': recettes - depenses,
    }
    
    coop = ParametreCoop.get()
    
    context = {
        'transactions': transactions,
        'resume': resume,
        'recettes': recettes,
        'depenses': depenses,
        'solde': recettes - depenses,
        'recettes_par_categorie': recettes_par_categorie,  # ← AJOUTÉ
        'depenses_par_categorie': depenses_par_categorie,  # ← AJOUTÉ
        'date_debut': date_debut,
        'date_fin': date_fin,
        'coop': coop,
        'date_generation': datetime.now(),
        'nom_fichier': f"rapport_financier_{datetime.now().strftime('%Y%m%d')}",
    }
    
    return generer_pdf('coop/pdf/rapport_financier.html', context)