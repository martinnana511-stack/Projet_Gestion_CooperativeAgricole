from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal


class VenteGroupee(models.Model):
    campagne = models.ForeignKey('coop.Campagne', on_delete=models.CASCADE)
    acheteur = models.CharField(max_length=155)
    telephone_acheteur = models.CharField(max_length=20, blank=True)
    date_vente = models.DateField()
    statut = models.CharField(
        max_length=15,
        choices=[('BROUILLON', 'En préparation'), ('REALISE', 'Réalisée')],
        default='BROUILLON'
    )

    class Meta:
        app_label = 'coop'

    def __str__(self):
        return f"Vente du {self.date_vente} - {self.acheteur} ({self.get_statut_display()})"


class LigneVenteGroupee(models.Model):
    vente_groupee = models.ForeignKey(VenteGroupee, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey('coop.Produit', on_delete=models.CASCADE)
    quantite_totale_vendue = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    prix_unitaire_vente = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    statut = models.CharField(
        max_length=15,
        choices=[('EN_ATTENTE', 'En attente'), ('REPARTIE', 'Répartie')],
        default='EN_ATTENTE'
    )

    class Meta:
        app_label = 'coop'

    @property
    def montant_total_ligne(self):
        return self.quantite_totale_vendue * self.prix_unitaire_vente

    def __str__(self):
        return f"{self.produit} — {self.quantite_totale_vendue} unités @ {self.prix_unitaire_vente} FCFA"


class RepartitionMembre(models.Model):
    ligne_vente = models.ForeignKey(        # CORRIGÉ : VenteGroupee → LigneVenteGroupee
        LigneVenteGroupee,
        on_delete=models.CASCADE,
        related_name='repartitions'
    )
    membre = models.ForeignKey(
        'coop.Membre',
        on_delete=models.CASCADE,
        limit_choices_to={'statut': 'VALIDE'}
    )
    # produit retiré : accessible via self.ligne_vente.produit
    quantite_apportee = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    montant_brut = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    montant_commission = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    montant_net = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    date_calcul = models.DateField(auto_now_add=True)

    class Meta:
        app_label = 'coop'
        unique_together = ['ligne_vente', 'membre']  # un membre = une répartition par ligne produit

    def __str__(self):
        return f"{self.membre} — {self.ligne_vente.produit} — net: {self.montant_net} FCFA"


class DividendeAnnuel(models.Model):
    membre = models.ForeignKey(
        'coop.Membre',
        on_delete=models.CASCADE,
        related_name='dividendes',
        limit_choices_to={'statut': 'VALIDE'}
    )
    exercice = models.CharField(max_length=4)
    montant_capital_detenu = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    montant_dividende = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))]
    )
    date_distribution = models.DateField(auto_now_add=True)

    class Meta:
        app_label = 'coop'
        unique_together = ['membre', 'exercice']

    def __str__(self):
        return f"{self.membre} — Exercice {self.exercice} — {self.montant_dividende} FCFA"