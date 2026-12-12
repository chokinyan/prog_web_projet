from django.urls import path

from . import api, views

app_name = "forum"

# Deux routes peuvent porter le même nom : Django choisit selon l'argument donné
# ({% url 'forum:sujet' %} ou {% url 'forum:sujet' sujet.pk %}).
urlpatterns = [
    path("", views.main, name="accueil"),
    path("fil/", views.FilView.as_view(), name="fil"),
<<<<<<< HEAD
    path("espace/<slug:slug>/", views.FilView.as_view(), name="fil_espace"),
    path("espace/<slug:slug>/creer/", views.CreerSujetView.as_view(), name="creer_sujet"),
    path("sujets/<int:pk>/", views.SujetView.as_view(), name="sujet"),
    path("sujets/<int:pk>/valider/<int:reponse_pk>/", views.ValiderReponseView.as_view(), name="valider_reponse"),
    path("publications/<int:pk>/supprimer/", views.SupprimerPublicationView.as_view(), name="supprimer_publication"),
    path("api/sujets/<int:pk>/reponses/", api.ReponsesApi.as_view(), name="api_reponses"),
    path("api/publications/<int:pk>/vote/", api.VoteApi.as_view(), name="api_vote"),
=======
    path("espaces/<slug:slug>/", views.FilView.as_view(), name="fil"),
    path("sujet/", views.SujetView.as_view(), name="sujet"),
    path("sujets/<int:pk>/", views.SujetView.as_view(), name="sujet"),
    path("sujets/<int:pk>/reponses/", views.ReponsesView.as_view(), name="reponses"),
    path("publications/<int:pk>/vote/", views.VoterView.as_view(), name="voter"),
    path("publications/<int:pk>/meilleure/", views.MeilleureReponseView.as_view(), name="meilleure"),
    path("sujets/<int:pk>/suivre/", views.SuivreView.as_view(), name="suivre"),
    path("informations/", views.InformationsView.as_view(), name="informations"),
    path("publications/<int:pk>/modifier/", views.ModifierView.as_view(), name="modifier"),
    path("publications/<int:pk>/supprimer/", views.SupprimerView.as_view(), name="supprimer"),
    path("notifications/", views.NotificationsView.as_view(), name="notifications"),
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
]
