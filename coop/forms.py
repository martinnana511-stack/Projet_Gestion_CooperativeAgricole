from django import forms
from .models.membres import Membre, Cotisation
from .models.exploitation import Entrepot, Produit, Campagne, Production, MouvementStock
from .models.emprunts import Emprunt
from .models.ventes import VenteGroupee, LigneVenteGroupee
from .models.finance import Achat, Transaction


# ============================================================
# MEMBRES
# ============================================================

class MembreForm(forms.ModelForm):
    class Meta:
        model = Membre
        fields = ['nom', 'prenom', 'telephone', 'email', 'adresse']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom'}),
            'prenom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Prénom'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Téléphone'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email'}),
            'adresse': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Adresse'}),
        }

class CotisationForm(forms.ModelForm):
    class Meta:
        model = Cotisation
        fields = ['membre', 'montant', 'periode', 'mode_paiement', 'statut']
        widgets = {
            'membre': forms.Select(attrs={'class': 'form-control'}),
            'montant': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Montant en FCFA'}),
            'periode': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Janvier 2026'}),
            'mode_paiement': forms.Select(attrs={'class': 'form-control'}),
            'statut': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'membre' in self.fields:
            self.fields['membre'].queryset = Membre.objects.filter(statut='VALIDE', actif=True, is_deleted=False)

# ============================================================
# EXPLOITATION
# ============================================================

class EntrepotForm(forms.ModelForm):
    class Meta:
        model = Entrepot
        fields = ['nom', 'lieu', 'type_entrepot', 'actif']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': "Nom de l'entrepôt"}),
            'lieu': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Emplacement géographique'}),
            'type_entrepot': forms.Select(attrs={'class': 'form-control'}),
            'actif': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ProduitForm(forms.ModelForm):
    class Meta:
        model = Produit
        fields = ['nom', 'type_produit', 'unite_mesure', 'actif']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom du produit'}),
            'type_produit': forms.Select(attrs={'class': 'form-control'}),
            'unite_mesure': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: KG, Litres, Sacs'}),
            'actif': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class CampagneForm(forms.ModelForm):
    class Meta:
        model = Campagne
        fields = ['nom', 'date_debut', 'date_fin', 'actif']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control'}),
            'date_debut': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'date_fin': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'actif': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        date_debut = cleaned_data.get('date_debut')
        date_fin = cleaned_data.get('date_fin')
        if date_debut and date_fin and date_fin < date_debut:
            raise forms.ValidationError("La date de fin ne peut pas être antérieure à la date de début.")
        return cleaned_data


class ProductionForm(forms.ModelForm):
    class Meta:
        model = Production
        fields = ['membre', 'produit', 'campagne', 'quantite', 'date_production']
        widgets = {
            'membre': forms.Select(attrs={'class': 'form-select'}),
            'produit': forms.Select(attrs={'class': 'form-select'}),
            'campagne': forms.Select(attrs={'class': 'form-select'}),
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'date_production': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['membre'].queryset = Membre.objects.filter(statut='VALIDE', actif=True, is_deleted=False)
        self.fields['produit'].queryset = Produit.objects.filter(type_produit='RECOLTE', actif=True)
        self.fields['campagne'].queryset = Campagne.objects.filter(actif=True)


class MouvementStockForm(forms.ModelForm):
    class Meta:
        model = MouvementStock
        fields = ['produit', 'entrepot', 'type_mouvement', 'motif', 'quantite', 'membre', 'date_mouvement', 'commentaire']
        widgets = {
            'produit': forms.Select(attrs={'class': 'form-select'}),
            'entrepot': forms.Select(attrs={'class': 'form-select'}),
            'type_mouvement': forms.Select(attrs={'class': 'form-select'}),
            'motif': forms.Select(attrs={'class': 'form-select'}),
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'membre': forms.Select(attrs={'class': 'form-select'}),
            'date_mouvement': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'commentaire': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['produit'].queryset = Produit.objects.filter(actif=True)
        self.fields['entrepot'].queryset = Entrepot.objects.filter(actif=True)
        self.fields['membre'].queryset = Membre.objects.filter(statut='VALIDE', actif=True, is_deleted=False)
        self.fields['membre'].required = False


# ============================================================
# EMPRUNTS
# ============================================================

class EmpruntForm(forms.ModelForm):
    class Meta:
        model = Emprunt
        fields = ['membre', 'produit', 'quantite', 'prix_unitaire_emprunt', 'date_emprunt', 'date_limite_remboursement']
        widgets = {
            'membre': forms.Select(attrs={'class': 'form-select'}),
            'produit': forms.Select(attrs={'class': 'form-select'}),
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'prix_unitaire_emprunt': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'date_emprunt': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'date_limite_remboursement': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['membre'].queryset = Membre.objects.filter(statut='VALIDE', actif=True, is_deleted=False)
        self.fields['produit'].queryset = Produit.objects.filter(type_produit__in=['INTRANT', 'MATERIEL'], actif=True)

    def clean(self):
        cleaned_data = super().clean()
        date_emprunt = cleaned_data.get('date_emprunt')
        date_limite = cleaned_data.get('date_limite_remboursement')
        if date_emprunt and date_limite and date_limite < date_emprunt:
            raise forms.ValidationError("La date limite de remboursement ne peut pas précéder la date d'emprunt.")
        return cleaned_data


# ============================================================
# VENTES GROUPÉES
# ============================================================

class VenteGroupeeForm(forms.ModelForm):
    class Meta:
        model = VenteGroupee
        fields = ['campagne', 'date_vente']
        widgets = {
            'campagne': forms.Select(attrs={'class': 'form-select'}),
            'date_vente': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['campagne'].queryset = Campagne.objects.filter(actif=True)


class LigneVenteGroupeeForm(forms.ModelForm):
    class Meta:
        model = LigneVenteGroupee
        # CORRECTION : Utilisation du nom exact du champ défini dans ton modèle ventes.py
        fields = ['produit', 'prix_unitaire_vente', 'quantite_totale_vendue']
        widgets = {
            'produit': forms.Select(attrs={'class': 'form-select'}),
            'prix_unitaire_vente': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'quantite_totale_vendue': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Quantité globale'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'produit' in self.fields:
            self.fields['produit'].queryset = Produit.objects.filter(type_produit='RECOLTE', actif=True)

# ============================================================
# FINANCE
# ============================================================

class AchatForm(forms.ModelForm):
    entrepot = forms.ModelChoiceField(
        queryset=Entrepot.objects.filter(type_entrepot='INTRANTS', actif=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="Entrepôt de destination",
        required=True
    )

    class Meta:
        model = Achat
        # CORRECTION : Ajout de 'entrepot' dans la liste des champs validés
        fields = ['produit', 'entrepot', 'quantite', 'prix_unitaire', 'fournisseur', 'numero_facture_fournisseur', 'date_achat']
        widgets = {
            'produit': forms.Select(attrs={'class': 'form-select'}),
            'quantite': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'prix_unitaire': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'fournisseur': forms.TextInput(attrs={'class': 'form-control'}),
            'numero_facture_fournisseur': forms.TextInput(attrs={'class': 'form-control'}),
            'date_achat': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['produit'].queryset = Produit.objects.filter(type_produit__in=['INTRANT', 'MATERIEL'], actif=True)


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['type_transaction', 'categorie', 'montant', 'description', 'date_transaction']
        widgets = {
            'type_transaction': forms.Select(attrs={'class': 'form-select'}),
            'categorie': forms.Select(attrs={'class': 'form-select'}),
            'montant': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'date_transaction': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }