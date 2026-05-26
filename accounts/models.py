from django.db import models
from django.contrib.auth.models import User

# accounts/models.py
from django.db import models
from django.contrib.auth.models import User

class Profil(models.Model):
    # Les rôles applicatifs internes de la coopérative
    ROLE = [
        ('DG', 'Directeur Général'),
        ('TRESORIER', 'Trésorier'),
        ('GESTIONNAIRE', 'Gestionnaire de Stock / Magasinier'),
        # Le rôle 'MEMBRE' n'est pas ici, car un paysan valide possède directement 
        # sa ligne dédiée dans coop.Membre liée au User.
    ]

    # Ceci est un lien unique et obligatoire vers le User Django natif
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil')
    
    # Attributs spécifiques au personnel administratif
    role = models.CharField(max_length=20, choices=ROLE, help_text="Rôle administratif au sein de la coopérative")
    telephone = models.CharField(max_length=20, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Profil Utilisateur Staff"
        verbose_name_plural = "Profils Utilisateurs Staff"

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} — {self.get_role_display()}"
