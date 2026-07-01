import secrets
import string
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import transaction

from coop.models.membres import Membre, Cotisation
from coop.models.emprunts import Emprunt


# ============================================================
# UTILITAIRE INTERNE
# ============================================================

import random

def _generer_mot_de_passe_temporaire():
    """
    Génère un mot de passe temporaire simple à retenir.
    Exemples : arachide42, cacao78, soleil31
    """
    mots_simples = [
        'arachide', 'cacao', 'coton', 'ble', 'mais', 'sorgho',
        'bleu', 'vert', 'soleil', 'pluie', 'recolte', 'champ',
        'saison', 'agri', 'template', 'fleur', 'arbre', 'eau'
    ]
    
    mot = random.choice(mots_simples)
    chiffres = random.randint(10, 99)
    
    return f"{mot}{chiffres}"


# ============================================================
# CYCLE DE VIE D'UN MEMBRE
# ============================================================

def valider_membre(membre_id):
    """
    Passe un membre de EN_ATTENTE à VALIDE.
    Crée le compte utilisateur Django pour permettre la connexion.
    Retourne un tuple (membre, mot_de_passe_temporaire) pour que
    le DG puisse le communiquer au membre.

    RÈGLE : seul un membre EN_ATTENTE peut être validé.
    SÉCURITÉ : transaction atomique — si la création du User échoue,
    le statut du membre ne change pas.
    """
    with transaction.atomic():
        membre = Membre.objects.get(id=membre_id)

        if membre.statut != 'EN_ATTENTE':
            raise ValidationError(
                f"Ce membre ne peut pas être validé (statut actuel : {membre.statut})"
            )

        # Anti-doublon : l'email est utilisé comme identifiant unique
        if User.objects.filter(username=membre.email).exists():
            raise ValidationError(
                f"Un compte existe déjà pour l'adresse {membre.email}."
            )

        mot_de_passe = _generer_mot_de_passe_temporaire()

        user = User.objects.create_user(
            username=membre.email,
            email=membre.email,
            first_name=membre.prenom,
            last_name=membre.nom,
            password=mot_de_passe
        )

        membre.user = user
        membre.statut = 'VALIDE'
        membre.date_adhesion = timezone.now().date()
        membre.save()

        # On retourne aussi le mot de passe pour que la vue l'affiche une seule fois au DG
        return membre, mot_de_passe


def rejeter_membre(membre_id):
    """
    Passe une demande d'adhésion de EN_ATTENTE à REJETE.
    L'historique est conservé, aucun compte utilisateur n'est créé.

    RÈGLE : seul un membre EN_ATTENTE peut être rejeté.
    """
    membre = Membre.objects.get(id=membre_id)

    if membre.statut != 'EN_ATTENTE':
        raise ValidationError(
            f"Ce membre ne peut pas être rejeté (statut actuel : {membre.statut})"
        )

    membre.statut = 'REJETE'
    membre.save()
    return membre


def resilier_adhesion_membre(membre_id):
    """
    Désactive un membre qui souhaite quitter la coopérative.
    Le statut passe à REJETE (historique conservé) et actif passe à False
    (accès bloqué immédiatement).

    RÈGLE : un membre avec une dette active (emprunt non soldé) ne peut pas
    résilier son adhésion. Il doit d'abord rembourser.
    """
    membre = Membre.objects.get(id=membre_id)

    dette = get_dette_membre(membre)
    if dette > 0:
        raise ValidationError(
            f"Résiliation impossible. {membre.nom} {membre.prenom} "
            f"a encore une dette de {dette} FCFA auprès de la coopérative."
        )

    # On utilise REJETE pour l'historique + actif=False pour bloquer l'accès
    membre.statut = 'REJETE'
    membre.actif = False
    membre.save()
    return membre


def modifier_profil_membre(membre_id, donnees_propres):
    """
    Permet à un membre de modifier ses données de contact (téléphone, adresse).
    Les champs sensibles (statut, email, user) ne doivent pas passer par ici —
    la vue doit filtrer les clés autorisées avant d'appeler cette fonction.
    """
    membre = Membre.objects.get(id=membre_id)
    for champ, valeur in donnees_propres.items():
        setattr(membre, champ, valeur)
    membre.save()
    return membre


# ============================================================
# DETTE ET ÉLIGIBILITÉ
# ============================================================

def get_dette_membre(membre):
    """
    Calcule la dette totale réelle d'un membre :
    somme de (quantité * prix unitaire - montant déjà remboursé)
    pour tous ses emprunts EN_COURS.
    Utilisé par resilier_adhesion_membre et peut_emprunter.
    """
    emprunts = Emprunt.objects.filter(membre=membre, statut='EN_COURS')
    total_dette = Decimal('0')

    for emprunt in emprunts:
        total_emprunte = emprunt.quantite * emprunt.prix_unitaire_emprunt
        total_dette += total_emprunte - emprunt.montant_rembourse

    return total_dette


def a_cotise(membre):
    """
    Vérifie si le membre a au moins une cotisation enregistrée.
    Condition préalable pour pouvoir emprunter des intrants.
    """
    return Cotisation.objects.filter(membre=membre).exists()


def est_a_jour_cotisation(membre):
    """
    Vérifie si la dernière cotisation du membre est à jour.
    Un membre EN_RETARD de cotisation ne peut pas emprunter.
    """
    derniere = membre.cotisations.order_by('-date_paiement').first()
    if not derniere:
        return False
    return derniere.statut == 'A_JOUR'


def peut_emprunter(membre):
    """
    Vérifie toutes les conditions d'éligibilité à un emprunt d'intrant :
    1. Avoir cotisé au moins une fois
    2. Être à jour de cotisation
    3. Ne pas avoir déjà 2 emprunts EN_COURS (limite réglementaire)

    Retourne (True, None) si éligible, (False, message_erreur) sinon.
    Appelé par octroyer_emprunt dans emprunt_service avant tout traitement.
    """
    if not a_cotise(membre):
        return False, f"{membre.nom} {membre.prenom} n'a jamais cotisé."

    if not est_a_jour_cotisation(membre):
        return False, f"{membre.nom} {membre.prenom} n'est pas à jour de cotisation."

    emprunts_actifs = Emprunt.objects.filter(membre=membre, statut='EN_COURS').count()
    if emprunts_actifs >= 2:
        return False, (
            f"{membre.nom} a déjà {emprunts_actifs} emprunt(s) en cours "
            "(maximum autorisé : 2)."
        )

    return True, None