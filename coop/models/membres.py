from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal


class Membre(models.Model):
    STATUT_CHOICES = [
        ('EN_ATTENTE', 'En attente'),
        ('VALIDE', 'Validé'),
        ('REJETE', 'Rejeté'),
    ]

    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='membre')
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    telephone = models.CharField(max_length=20)
    email = models.EmailField(unique=True)
    adresse = models.CharField(max_length=255, blank=True)
    statut = models.CharField(max_length=15, choices=STATUT_CHOICES, default='EN_ATTENTE')
    date_adhesion = models.DateField(null=True, blank=True)
    actif = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        app_label = 'coop'
        verbose_name = "Membre"
        verbose_name_plural = "Membres"

    def __str__(self):
        return f"{self.nom.upper()} {self.prenom}"


class Cotisation(models.Model):
    STATUT_PAIEMENT = [
        ('A_JOUR', 'À jour'),
        ('EN_RETARD', 'En retard'),
    ]
    membre = models.ForeignKey(Membre, on_delete=models.CASCADE, related_name='cotisations')
    montant = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('10000.00'))])
    periode = models.CharField(max_length=50)
    mode_paiement = models.CharField(max_length=50, default="Espèce")
    statut = models.CharField(max_length=15, choices=STATUT_PAIEMENT, default='A_JOUR')
    date_paiement = models.DateField() # la cotisation 

    class Meta:
        app_label = 'coop'