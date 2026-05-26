from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal

class Emprunt(models.Model):
    STATUT_CHOICES = [('EN_COURS', 'En cours'), ('REMBOURSE', 'Remboursé'), ('EN_RETARD', 'En retard')]
    membre = models.ForeignKey('coop.Membre', on_delete=models.CASCADE, related_name='emprunts', limit_choices_to={'statut': 'VALIDE'})
    produit = models.ForeignKey('coop.Produit', on_delete=models.CASCADE)
    quantite = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    prix_unitaire_emprunt = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))])
    montant_rembourse = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(Decimal('0.00'))])
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='EN_COURS')
    date_emprunt = models.DateField()
    date_limite_remboursement = models.DateField(null=True, blank=True)

    class Meta:
        app_label = 'coop'
    
    # fichier touché
    @property
    def total_du(self):
        """Montant total de l'emprunt (quantité * prix unitaire)"""
        return self.quantite * self.prix_unitaire_emprunt

    @property
    def reste_a_payer(self):
        """Montant restant à rembourser"""
        reste =self.total_du - self.montant_rembourse
        return max(reste,0)
        


class RemboursementEmprunt(models.Model):
    emprunt = models.ForeignKey(Emprunt, on_delete=models.CASCADE, related_name='remboursements')
    montant_rembourse = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    date_remboursement = models.DateField()
    commentaire = models.TextField(blank=True)

    class Meta:
        app_label = 'coop'
        