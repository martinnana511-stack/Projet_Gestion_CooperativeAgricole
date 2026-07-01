# README - Projet Coopérative Agricole (AgriCoop)

Application web de gestion complète pour coopératives agricoles : suivi des membres, cotisations, productions, stocks, ventes groupées, emprunts et comptabilité simplifiée.

## NB: lisez le fichier jusqu'à la fin

## Structure du projet

Deux applications Django :
- `accounts` : authentification + profils (rôles)
- `coop` : tout le métier (membres, stock, ventes, finance)

## Architecture du code

- `models/` : structure des tables + propriétés simples
- `services/` : toute la logique métier (calculs, validations, orchestrations)
- `views/` : appel des services
- `reports/` : requêtes complexes et génération PDF

## Rôles et permissions

| Rôle | Accès |
|------|-------|
| **DG** | Dashboard général, validation membres, emprunts, rapports |
| **Trésorier** | Transactions, cotisations, validation ventes/achats |
| **Gestionnaire** | Stocks, productions, préparation des ventes |
| **Membre** | Consultation récoltes, emprunts, dividendes |

## Cycle de vie d’un membre

- **EN_ATTENTE** : candidat, pas de compte utilisateur, pas d’accès privé
- **VALIDE** : membre actif, compte utilisateur créé par le DG
- **REJETE** : refusé, historique conservé

## Espaces de l’application

- `/` : pages publiques (accueil, produits, inscription)
- `/coop/` : accès privé nécessitant authentification
- `/admin/` : interface d'administration Django

## Comptes de démonstration

### DG
- Nom : `admin`
- Mot de passe : `admin123@`

### Gestionnaire
- Nom : `Martin`
- Mot de passe : `admin123@`

### Trésorier
- Nom : `Zalissa`
- Mot de passe : `admin123@`

### Membres (test)

| Identifiant | Mot de passe |
|-------------|--------------|
| `raji@gmail.com` | `eau96` |
| `aris@gmail.com` | `admin123@` |

> 💡 Les membres peuvent changer leur mot de passe depuis leur dashboard.

## Création des comptes personnel (DG, Trésorier, Gestionnaire)

Les comptes pour le personnel se créent **uniquement** dans l'interface d'administration Django.

### Étapes :

1. Aller dans `/admin/auth/user/add/`
2. Créer un utilisateur (username, email, mot de passe)
3. Aller dans `/admin/accounts/profil/add/`
4. Sélectionner l'utilisateur et lui attribuer un rôle (`DG`, `TRESORIER`, `GESTIONNAIRE`)

> 💡 Les membres agriculteurs s'inscrivent via le formulaire public et sont validés par le DG. Leur compte utilisateur est créé automatiquement à la validation.

## Données de base à créer (admin Django)

| Élément | Où | Valeur |
|---------|-----|--------|
| **Campagne active** | `/admin/coop/campagne/add/` | Nom: "Campagne 2024-2025", Actif: Oui |
| **Paramètres coop** | `/admin/coop/parametrecoop/1/change/` | Taux commission: 10%, Nom coop, Adresse, Téléphone, Email |

> 💡 La campagne n'est pas créée via l'interface utilisateur mais uniquement dans l'admin Django (donnée de référence annuelle).

## Identifiants de connexion

- **Membres** : 📧 adresse email
- **Personnel** : 👤 nom d'utilisateur

## Lancement du projet

```bash
python -m venv venv
venv\Scripts\activate   # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver