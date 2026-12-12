<<<<<<< HEAD
from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
=======
from django.contrib.auth.views import LogoutView
from django.urls import path
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906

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
    path(
        "deconnexion/",
        auth_views.LogoutView.as_view(next_page=reverse_lazy("comptes:connexion")),
        name="deconnexion",
    ),
]