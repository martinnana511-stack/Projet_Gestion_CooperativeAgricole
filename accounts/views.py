from django.shortcuts import render, redirect
from django.contrib.auth import login as auth_login, logout as auth_logout
from .forms import ConnexionForm

def connexion_view(request):
    """Gère la connexion des utilisateurs et les redirige selon leur rôle."""
    if request.user.is_authenticated:
        return redirect('accounts:all_dashboard')

    if request.method == 'POST':
        form = ConnexionForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            return redirect('accounts:all_dashboard')
    else:
        form = ConnexionForm()
        
    return render(request, 'accounts/login.html', {'form': form})


def deconnexion_view(request):
    """Ferme la session et renvoie vers la page d'accueil publique."""
    auth_logout(request)
    return redirect('coop:accueil_public')


def all_dashboard(request):

    if not request.user.is_authenticated:
        return redirect('accounts:connexion')

    # AGRICULTEUR
    if hasattr(request.user, 'membre'):

        membre = request.user.membre

        if not membre.actif or membre.statut != 'VALIDE':
            return redirect('accounts:connexion')

        return redirect('coop:dashboard_membre')

    # PERSONNEL
    if hasattr(request.user, 'profil'):

        role = request.user.profil.role

        if role == 'DG':
            return redirect('coop:dashboard_admin')

        elif role == 'TRESORIER':
            return redirect('coop:dashboard_tresorier')

        elif role == 'GESTIONNAIRE':
            return redirect('coop:dashboard_gestionnaire')

    # ADMIN TECHNIQUE OU UTILISATEUR INCONNU
    return redirect('coop:accueil_public')