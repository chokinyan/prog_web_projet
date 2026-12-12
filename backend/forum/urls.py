from django.urls import path

from . import api, views

app_name = "forum"

urlpatterns = [
    path("", views.main, name="accueil"),
    path("fil/", views.FilView.as_view(), name="fil"),
    path("espace/<slug:slug>/", views.FilView.as_view(), name="fil_espace"),
    path("espace/<slug:slug>/creer/", views.CreerSujetView.as_view(), name="creer_sujet"),
    path("sujets/<int:pk>/", views.SujetView.as_view(), name="sujet"),
    path("sujets/<int:pk>/valider/<int:reponse_pk>/", views.ValiderReponseView.as_view(), name="valider_reponse"),
    path("publications/<int:pk>/supprimer/", views.SupprimerPublicationView.as_view(), name="supprimer_publication"),
    path("api/sujets/<int:pk>/reponses/", api.ReponsesApi.as_view(), name="api_reponses"),
    path("api/publications/<int:pk>/vote/", api.VoteApi.as_view(), name="api_vote"),
]
