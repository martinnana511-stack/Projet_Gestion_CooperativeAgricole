from django.urls import path
from . import views

app_name = 'coop'

urlpatterns = [
    # ============================================================
    # ESPACE PUBLIC
    # ============================================================
    path('', views.accueil_public, name='accueil_public'),
    path('public/produits/', views.produits_public, name='produits_public'),
    path('public/inscription/', views.inscription_public, name='inscription_public'),

    # ============================================================
    # DASHBOARDS
    # ============================================================
    path('dashboard/dg/', views.dashboard_admin, name='dashboard_admin'),
    path('dashboard/tresorier/', views.dashboard_tresorier, name='dashboard_tresorier'),
    path('dashboard/gestionnaire/', views.dashboard_gestionnaire, name='dashboard_gestionnaire'),
    path('dashboard/membre/', views.dashboard_membre, name='dashboard_membre'),

    # ============================================================
    # MEMBRES
    # ============================================================
    path('membres/', views.liste_membres, name='liste_membres'),
    path('membres/<int:pk>/', views.detail_membre, name='detail_membre'),
    path('membres/<int:pk>/valider/', views.valider_candidat, name='valider_candidat'),
    path('membres/<int:pk>/rejeter/', views.rejeter_candidat, name='rejeter_candidat'),
    # CORRIGÉ : chat_retrait_membre → retrait_membre (nom de vue renommé dans views.py)
    path('membres/<int:pk>/resilier/', views.retrait_membre, name='retrait_membre'),
    path('profil/editer/', views.editer_profil_agriculteur, name='editer_profil_agriculteur'),

    # ============================================================
    # COTISATIONS
    # ============================================================
    path('cotisations/', views.liste_cotisations, name='liste_cotisations'),
    path('cotisations/ajouter/', views.ajouter_cotisation, name='ajouter_cotisation'),

    # ============================================================
    # PRODUITS & ENTREPÔTS
    # ============================================================
    path('produits/', views.liste_produits, name='liste_produits'),
    path('produits/ajouter/', views.ajouter_produit, name='ajouter_produit'),
    path('produits/<int:pk>/desactiver/', views.desactiver_produit, name='desactiver_produit'),
    path('produits/<int:pk>/modifier/', views.modifier_produit, name='modifier_produit'),
    path('entrepots/', views.liste_entrepots, name='liste_entrepots'),
    path('entrepots/ajouter/', views.ajouter_entrepot, name='ajouter_entrepot'),
    path('entrepots/<int:pk>/stock/', views.stock_par_entrepot, name='stock_par_entrepot'),

    # ============================================================
    # STOCK
    # ============================================================
    path('stock/mouvements/', views.liste_mouvements, name='liste_mouvements'),

    # ============================================================
    # PRODUCTIONS
    # ============================================================
    path('productions/', views.liste_productions, name='liste_productions'),
    path('productions/ajouter/', views.ajouter_production, name='ajouter_production'),

    # ============================================================
    # EMPRUNTS
    # ============================================================
    path('emprunts/', views.liste_emprunts, name='liste_emprunts'),
    path('emprunts/ajouter/', views.ajouter_emprunt, name='ajouter_emprunt'),
    path('emprunts/<int:emprunt_id>/rembourser/', views.rembourser_emprunt, name='rembourser_emprunt'),

    # ============================================================
    # VENTES GROUPÉES
    # ============================================================
    path('ventes/', views.liste_ventes, name='liste_ventes'),
    #création par le Gestionnaire
    path('ventes/creer/', views.creer_vente, name='creer_vente'),
    path('ventes/<int:pk>/', views.detail_vente, name='detail_vente'),
    #réalisation par le Trésorier
    path('ventes/<int:pk>/realiser/', views.realiser_vente, name='realiser_vente'),
    path('ventes/<int:pk>/facture/', views.generer_facture_vente, name='facture_vente'),
    path('ventes/<int:vente_id>/ligne/ajouter/', views.ajouter_ligne_vente, name='ajouter_ligne_vente'),
    
    # ============================================================
    # ACHATS
    # ============================================================
    # AJOUT : les deux URLs manquantes pour le cycle complet
    path('achats/', views.liste_achats, name='liste_achats'),
    path('achats/ajouter/', views.ajouter_achat, name='ajouter_achat'),
    path('achats/<int:achat_id>/valider/', views.valider_achat, name='valider_achat'),
    path('achats/<int:achat_id>/bon/', views.generer_bon_achat, name='bon_achat'),
    # ============================================================
    # FINANCE
    # ============================================================
    path('finance/transactions/', views.liste_transactions, name='liste_transactions'),
    path('finance/transactions/ajouter/', views.ajouter_transaction, name='ajouter_transaction'),
    path('finance/rapport/', views.generer_rapport_financier, name='rapport_financier'),

    # ============================================================
    # DIVIDENDES
    # ============================================================
    path('finance/dividendes/', views.liste_dividendes, name='liste_dividendes'),
    path('finance/cloture/', views.cloturer_exercice, name='cloturer_exercice'),
    path('finance/dividendes/supprimer/<str:exercice>/', views.supprimer_dividendes_exercice, name='supprimer_dividendes_exercice'),
]