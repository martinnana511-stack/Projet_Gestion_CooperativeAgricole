from django.contrib import admin
from django.utils.html import format_html
from .models.membres import Membre, Cotisation
from .models.exploitation import Entrepot, Produit, Campagne, Production, MouvementStock
from .models.emprunts import Emprunt, RemboursementEmprunt
from .models.ventes import VenteGroupee, LigneVenteGroupee, RepartitionMembre, DividendeAnnuel
from .models.finance import Achat, Transaction
from .models.configuration import ParametreCoop


# ============================================================
# PARAMETRES
# ============================================================

@admin.register(ParametreCoop)
class ParametreCoopAdmin(admin.ModelAdmin):
    list_display = ['taux_commission', 'created_at', 'updated_at']
    
    def has_add_permission(self, request):
        return not ParametreCoop.objects.exists()
    
    def has_delete_permission(self, request, obj=None):
        return False


# ============================================================
# MEMBRES
# ============================================================

class CotisationInline(admin.TabularInline):
    model = Cotisation
    extra = 0
    fields = ['montant', 'periode', 'mode_paiement', 'statut', 'date_paiement']
    readonly_fields = ['date_paiement']


@admin.register(Membre)
class MembreAdmin(admin.ModelAdmin):
    list_display = ['nom', 'prenom', 'telephone', 'email', 'statut_badge', 'date_adhesion', 'actif']
    list_filter = ['statut', 'actif', 'date_adhesion']
    search_fields = ['nom', 'prenom', 'telephone', 'email']
    exclude = ['user']
    inlines = [CotisationInline]

    def statut_badge(self, obj):
        colors = {
            'VALIDE': '#28a745',
            'EN_ATTENTE': '#ffc107',
            'REJETE': '#dc3545',
        }
        return format_html(
            '<span style="color: white; background-color: {}; padding: 3px 8px; border-radius: 4px; font-weight: bold;">{}</span>',
            colors.get(obj.statut, '#6c757d'),
            obj.get_statut_display() if hasattr(obj, 'get_statut_display') else obj.statut
        )
    statut_badge.short_description = 'Statut'


@admin.register(Cotisation)
class CotisationAdmin(admin.ModelAdmin):
    list_display = ['membre', 'montant', 'periode', 'mode_paiement', 'statut', 'date_paiement']
    list_filter = ['statut', 'mode_paiement', 'date_paiement']
    search_fields = ['membre__nom', 'membre__prenom', 'periode']


# ============================================================
# EXPLOITATION
# ============================================================

@admin.register(Entrepot)
class EntrepotAdmin(admin.ModelAdmin):
    list_display = ['nom', 'lieu', 'type_entrepot', 'actif']
    list_filter = ['type_entrepot', 'actif']
    search_fields = ['nom']


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ['nom', 'type_produit', 'unite_mesure', 'actif']
    list_filter = ['type_produit', 'actif']
    search_fields = ['nom']


@admin.register(Campagne)
class CampagneAdmin(admin.ModelAdmin):
    list_display = ['nom', 'date_debut', 'date_fin', 'actif']
    list_filter = ['actif']
    search_fields = ['nom']


@admin.register(Production)
class ProductionAdmin(admin.ModelAdmin):
    list_display = ['membre', 'produit', 'campagne', 'quantite', 'date_production']
    list_filter = ['campagne', 'produit']
    search_fields = ['membre__nom', 'membre__prenom', 'produit__nom']
    readonly_fields = []

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "produit":
            kwargs["queryset"] = Produit.objects.filter(type_produit='RECOLTE', actif=True)
        if db_field.name == "membre":
            kwargs["queryset"] = Membre.objects.filter(statut='VALIDE', actif=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(MouvementStock)
class MouvementStockAdmin(admin.ModelAdmin):
    list_display = ['produit', 'entrepot', 'type_mouvement', 'motif', 'quantite', 'date_mouvement']
    list_filter = ['type_mouvement', 'motif', 'entrepot']
    search_fields = ['produit__nom']
    readonly_fields = []


# ============================================================
# EMPRUNTS
# ============================================================

@admin.register(Emprunt)
class EmpruntAdmin(admin.ModelAdmin):
    list_display = ['membre', 'produit', 'quantite', 'prix_unitaire_emprunt', 'montant_rembourse', 'reste_a_payer', 'statut', 'date_emprunt']
    list_filter = ['statut', 'produit', 'date_limite_remboursement']
    search_fields = ['membre__nom', 'membre__prenom', 'produit__nom']
    readonly_fields = []

    def reste_a_payer(self, obj):
        total_du = obj.quantite * obj.prix_unitaire_emprunt
        reste = total_du - obj.montant_rembourse
        return f"{reste:,.0f} FCFA"
    reste_a_payer.short_description = 'Reste à Payer'


@admin.register(RemboursementEmprunt)
class RemboursementEmpruntAdmin(admin.ModelAdmin):
    list_display = ['emprunt', 'montant_rembourse', 'date_remboursement']
    list_filter = ['date_remboursement']
    readonly_fields = []


# ============================================================
# VENTES GROUPÉES
# ============================================================

class LigneVenteGroupeeInline(admin.TabularInline):
    model = LigneVenteGroupee
    extra = 1
    fields = ['produit', 'prix_unitaire_vente', 'quantite_totale_vendue']


@admin.register(VenteGroupee)
class VenteGroupeeAdmin(admin.ModelAdmin):
    list_display = ['campagne', 'acheteur', 'date_vente', 'statut']
    list_filter = ['statut', 'date_vente', 'campagne']
    inlines = [LigneVenteGroupeeInline]
    readonly_fields = []


@admin.register(LigneVenteGroupee)
class LigneVenteGroupeeAdmin(admin.ModelAdmin):
    list_display = ['vente_groupee', 'produit', 'prix_unitaire_vente', 'quantite_totale_vendue', 'montant_total_ligne']
    list_filter = ['produit']
    search_fields = ['produit__nom']


@admin.register(RepartitionMembre)
class RepartitionMembreAdmin(admin.ModelAdmin):
    list_display = ['ligne_vente', 'membre', 'quantite_apportee', 'montant_brut', 'montant_commission', 'montant_net']
    list_filter = ['ligne_vente__produit']
    search_fields = ['membre__nom', 'membre__prenom']
    readonly_fields = []

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "membre":
            object_id = request.resolver_match.kwargs.get('object_id')
            if object_id:
                repartition = RepartitionMembre.objects.get(pk=object_id)
                membres_producteurs = Production.objects.filter(
                    produit=repartition.ligne_vente.produit
                ).values_list('membre_id', flat=True)
                kwargs["queryset"] = Membre.objects.filter(id__in=membres_producteurs, statut='VALIDE')
            else:
                kwargs["queryset"] = Membre.objects.filter(statut='VALIDE')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(DividendeAnnuel)
class DividendeAnnuelAdmin(admin.ModelAdmin):
    list_display = ['membre', 'exercice', 'montant_capital_detenu', 'montant_dividende', 'date_distribution']
    list_filter = ['exercice']
    search_fields = ['membre__nom', 'membre__prenom']


# ============================================================
# FINANCE
# ============================================================

@admin.register(Achat)
class AchatAdmin(admin.ModelAdmin):
    list_display = ['produit', 'quantite', 'prix_unitaire', 'montant_total', 'fournisseur', 'date_achat', 'statut']
    list_filter = ['date_achat', 'fournisseur', 'statut']
    search_fields = ['produit__nom', 'fournisseur']
    readonly_fields = ['created_at']

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "produit":
            kwargs["queryset"] = Produit.objects.filter(type_produit__in=['INTRANTS', 'MATERIEL'], actif=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['type_transaction', 'categorie', 'montant', 'description', 'date_transaction']
    list_filter = ['type_transaction', 'categorie', 'date_transaction']
    search_fields = ['description']
    readonly_fields = ['created_at']