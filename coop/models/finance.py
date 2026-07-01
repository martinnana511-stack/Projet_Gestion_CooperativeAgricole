from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal

class Achat(models.Model):
    STATUT_CHOICES = [
        ('ENREGISTRE', 'Enregistré'),
        ('VALIDE', 'Validé par le trésorier'),
    ]
    produit = models.ForeignKey('coop.Produit', on_delete=models.CASCADE, related_name='achats')
    quantite = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    fournisseur = models.CharField(max_length=100)
    telephone_fournisseur = models.CharField(max_length=20, blank=True)
    numero_facture_fournisseur = models.CharField(max_length=100, blank=True)
    date_achat = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    entrepot = models.ForeignKey(
        'coop.Entrepot',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Entrepôt de destination des intrants"
    )
    statut = models.CharField(
        max_length=10,
        choices=STATUT_CHOICES,
        default='ENREGISTRE'
    )
    
    class Meta:
        verbose_name = "Achat"
        verbose_name_plural = "Achats"
        ordering = ['-date_achat']

    @property
    def montant_total(self):
        return self.quantite * self.prix_unitaire

    def __str__(self):
        return f"Achat #{self.id} — {self.produit} ({self.fournisseur})"


class Transaction(models.Model):
    TYPE_CHOICES = [
        ('RECETTE', 'Recette'),
        ('DEPENSE', 'Dépense'),
    ]
    CATEGORIE_CHOICES = [
        ('VENTE_GROUPEE', 'Vente groupée'),
        ('COTISATION', 'Cotisation membre'),
        ('ACHAT', 'Achat intrant/matériel'),
        ('TRANSPORT', 'Transport'),
        ('SALAIRE', 'Salaire'),
        ('ENTRETIEN', 'Entretien matériel'),
        ('AUTRE', 'Autre'),
    ]

    type_transaction = models.CharField(max_length=10, choices=TYPE_CHOICES)
    categorie = models.CharField(max_length=20, choices=CATEGORIE_CHOICES)
    montant = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    description = models.TextField(blank=True)
    date_transaction = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    vente = models.OneToOneField(
        'coop.VenteGroupee',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transaction'
    )
    achat = models.OneToOneField(
        'coop.Achat',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transaction'
    )
    class Meta:
        verbose_name = "Transaction"
        verbose_name_plural = "Transactions"
        ordering = ['-date_transaction']
        indexes = [models.Index(fields=['date_transaction'])]

    def __str__(self):
        return f"{self.type_transaction} — {self.montant} FCFA ({self.categorie})"