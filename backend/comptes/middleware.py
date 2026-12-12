"""Traitements appliqués à chaque requête (voir MIDDLEWARE dans settings.py)."""

from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect


class SuspensionMiddleware:
    """Déconnecte un compte suspendu, même s'il était déjà connecté."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.user.est_suspendu:
            logout(request)
            messages.error(request, "Ton compte est suspendu.")
            return redirect("comptes:connexion")
        return self.get_response(request)
