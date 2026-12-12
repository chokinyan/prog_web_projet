from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .views import ConnexionMethodesView, ConnexionView, InscriptionView

app_name = "comptes"

urlpatterns = [
    path(
        "connexion/",
        ConnexionMethodesView.as_view(),
        name="connexion",
    ),
    path(
        "connexion/mot-de-passe/",
        ConnexionView.as_view(),
        name="connexion_mot_de_passe",
    ),
    path(
        "inscription/",
        InscriptionView.as_view(),
        name="inscription",
    ),
    path(
        "deconnexion/",
        auth_views.LogoutView.as_view(next_page=reverse_lazy("comptes:connexion")),
        name="deconnexion",
    ),
]