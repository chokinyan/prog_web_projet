"""Contrôle d'accès aux pages de modération."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


class AdminMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Réservé aux administrateurs."""

    def test_func(self):
        """Vrai pour un administrateur."""
        return self.request.user.est_admin


class ModerationMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Réservé aux administrateurs et aux modérateurs d'au moins un espace."""

    def test_func(self):
        """Vrai pour un administrateur ou un modérateur."""
        return self.request.user.est_moderateur
