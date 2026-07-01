from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('', views.connexion_view, name='connexion'),           # page de connexion
    path('deconnexion/', views.deconnexion_view, name='deconnexion'),
    path('aiguillage/', views.all_dashboard, name='all_dashboard'),
    path('changer-mot-de-passe/', views.changer_mot_de_passe, name='changer_mot_de_passe'),
]