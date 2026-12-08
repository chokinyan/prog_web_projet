from django.urls import path

from . import views

app_name = "forum"

urlpatterns = [
    path("", views.main, name="accueil"),
    path("fil/", views.fil, name="fil"),
    path("sujet/", views.sujet, name="sujet"),
]
