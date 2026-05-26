from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Profil

@receiver(post_save, sender=User)
def gerer_creation_profil(sender, instance, created, **kwargs):
    """Crée le profil de sécurité uniquement pour le personnel (staff)."""
    if created:
        if not hasattr(instance, 'profil'):
            if instance.is_superuser:
                # Le premier superuser créé en ligne de commande devient DG
                Profil.objects.create(user=instance, role='DG')
            elif instance.is_staff:
                # L'employé est créé sans rôle par défaut, le DG choisira dans l'admin
                Profil.objects.create(user=instance, role='')
            else:
                # C'est un agriculteur (créé via l'application coop).
                # On ne lui crée PAS de profil ici. Sa ligne dans coop.Membre suffit.
                pass