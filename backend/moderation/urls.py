from django.urls import path

from .views import (
    ActionComptesView, DecisionView, SignalementsView, SignalerView,
    TableauDeBordView, UtilisateursView,
)

app_name = "moderation"

urlpatterns = [
    path("", TableauDeBordView.as_view(), name="tableau_de_bord"),
    path("utilisateurs/", UtilisateursView.as_view(), name="utilisateurs"),
    path("comptes/", ActionComptesView.as_view(), name="action_comptes"),
    path(
        "signalements/",
        SignalementsView.as_view(),
        name="signalements",
    ),
    path("publications/<int:pk>/decision/", DecisionView.as_view(), name="decision"),
    path("signalements/<int:pk>/", SignalerView.as_view(), name="signaler"),
]
