"""Routes de la modération (à inclure sous « moderation/ »)."""
from django.urls import path

from . import views

app_name = 'moderation'

urlpatterns = [
    path('', views.TableauDeBordView.as_view(), name='tableau'),
    path('inscriptions/valider/', views.ValiderInscriptionsView.as_view(),
         name='valider_inscriptions'),
    path('utilisateurs/', views.UtilisateursView.as_view(), name='utilisateurs'),
    path('utilisateurs/<int:pk>/statut/', views.StatutCompteView.as_view(),
         name='statut_compte'),
    path('signalements/', views.SignalementsView.as_view(), name='signalements'),
    path('publications/<int:pk>/decision/', views.DecisionView.as_view(), name='decision'),
    path('publications/<int:pk>/signaler/', views.SignalerView.as_view(), name='signaler'),
    path('journal/', views.JournalView.as_view(), name='journal'),
]
