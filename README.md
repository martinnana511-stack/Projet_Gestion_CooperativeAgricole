# README - Projet Coopérative Agricole

## Structure du projet

Deux applications Django :
- accounts : authentification + profils (rôles)
- coop : tout le métier (membres, stock, ventes, finance)

## Règle d’imports dans coop/models/

Il est interdit d’importer un fichier depuis un autre fichier du dossier models/.

Exemple interdit :
from .membres import Membre

Exemple autorisé (chaîne Django) :
membre = models.ForeignKey("Membre", on_delete=models.CASCADE)

Pourquoi ?
- éviter les imports circulaires
- éviter le couplage fort entre fichiers
- Django résout les noms automatiquement

## Où va la logique métier ?

- models/ : structure des tables + propriétés simples (ex: montant_total)
- services/ : toute la logique métier (calculs, validations, orchestrations)
- views/ : appel des services, jamais de calcul direct

## Cycle de vie d’un membre

EN_ATTENTE : candidat, pas de compte utilisateur, pas d’accès privé
VALIDE     : membre actif, compte utilisateur créé par le DG
REJETE     : refusé, historique conservé

## Espaces de l’application

- URL / : pages publiques (accueil, inscription, contact)
- URL /coop/ : accès privé nécessitant authentification

## Lancement du projet

python -m venv venv
source venv/bin/activate (ou venv\Scripts\activate sous Windows)
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# il faut installer xhtml2pdf