"""Contrôle d'accès aux pages de modération."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

from forum.models import Adhesion


class AdminMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Réservé aux administrateurs."""

    def test_func(self):
        return self.request.user.est_admin


class ModerationMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Réservé aux administrateurs et aux modérateurs d'au moins un espace."""

    def test_func(self):
        user = self.request.user
        return user.est_admin or user.adhesions.filter(
            role_espace=Adhesion.Role.MODERATEUR).exists()
