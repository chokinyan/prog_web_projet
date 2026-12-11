from django.contrib.auth.views import LogoutView
from django.urls import path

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
    # LogoutView n'accepte que POST : un simple lien ne peut pas déconnecter.
    path(
        "deconnexion/",
        LogoutView.as_view(next_page="comptes:connexion"),
        name="deconnexion",
    ),
    path(
        "inscription/",
        InscriptionView.as_view(),
        name="inscription",
    ),
]