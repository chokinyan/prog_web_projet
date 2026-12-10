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
    path(
        "inscription/",
        InscriptionView.as_view(),
        name="inscription",
    ),
]