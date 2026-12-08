from django.urls import path
from django.views.generic import TemplateView

from .views import InscriptionView

app_name = "comptes"

urlpatterns = [
    path(
        "connexion/",
        TemplateView.as_view(template_name="connexion.html"),
        name="connexion",
    ),
    path(
        "connexion/mot-de-passe/",
        TemplateView.as_view(template_name="connexion-mot-de-passe.html"),
        name="connexion_mot_de_passe",
    ),
    path(
        "inscription/",
        InscriptionView.as_view(),
        name="inscription",
    ),
]
