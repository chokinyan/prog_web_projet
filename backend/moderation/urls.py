from django.urls import path
from django.views.generic import TemplateView

from .views import SignalerView

app_name = "moderation"

urlpatterns = [
    path(
        "",
        TemplateView.as_view(template_name="admin-tableau-de-bord.html"),
        name="tableau_de_bord",
    ),
    path(
        "utilisateurs/",
        TemplateView.as_view(template_name="admin-utilisateurs.html"),
        name="utilisateurs",
    ),
    path(
        "signalements/",
        TemplateView.as_view(template_name="admin-signalements.html"),
        name="signalements",
    ),
    path("signalements/<int:pk>/", SignalerView.as_view(), name="signaler"),
]
