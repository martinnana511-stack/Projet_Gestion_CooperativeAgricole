# fichier créé manuellement aussi
# accounts/forms.py
from django import forms
from django.contrib.auth.forms import AuthenticationForm

class ConnexionForm(AuthenticationForm):
    """Formulaire de connexion stylisé avec Bootstrap 5."""
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': "Nom d'utilisateur ou Email"
        }),
        label="Identifiant"
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': "********"
        }),
        label="Mot de passe"
    )