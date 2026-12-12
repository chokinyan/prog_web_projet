"""Mixins de contrôle d'accès pour les vues basées sur des classes."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import get_object_or_404

from forum.models import Espace


class EspaceMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Vue liée à un espace : réservée aux membres de cet espace."""

    def get_espace(self):
        if not hasattr(self, "_espace"):
            slug = self.kwargs.get("slug")
            if slug:
                self._espace = get_object_or_404(Espace, slug=slug)
            else:
                self._espace = self.request.user.espaces.order_by("nom").first()
        return self._espace

    @property
    def espace(self):
        return self.get_espace()

    def test_func(self):
        return self.request.user.est_admin or (
            self.espace is not None and self.request.user.est_membre(self.espace)
        )


class ModerateurMixin(EspaceMixin):
    def test_func(self):
        return self.espace is not None and self.request.user.peut_moderer(self.espace)


class AdminMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.est_admin
