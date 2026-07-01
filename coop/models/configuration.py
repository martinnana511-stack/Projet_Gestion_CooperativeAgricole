from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal

class ParametreCoop(models.Model):
    taux_commission = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=10.00,
        help_text="Taux de commission prélevé par la coop sur chaque vente (%)",
        validators=[MinValueValidator(Decimal('2.00'))]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    nom_coop = models.CharField(
        max_length=200,
        default="Coopérative Agricole",
        help_text="Nom officiel de la coopérative (affiché sur les factures)"
    )
    adresse_coop = models.CharField(
        max_length=255,
        blank=True,
        help_text="Adresse physique de la coopérative"
    )
    telephone_coop = models.CharField(
        max_length=20,
        blank=True,
        help_text="Numéro de téléphone principal"
    )
    email_coop = models.EmailField(
        blank=True,
        help_text="Email de contact (optionnel)"
    )

    class Meta:
        app_label = 'coop'  # Sécurité cruciale pour ton dossier models/
        verbose_name = "Paramètre de la coopérative"

    def __str__(self):
        return f"Taux de commission : {self.taux_commission}%"

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)