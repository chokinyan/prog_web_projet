# comptes/views.py
from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView

from .forms import InscriptionForm


class AccueilView(TemplateView):
    """Page publique (index.html)."""
    template_name = 'comptes/accueil.html'


class InscriptionView(FormView):
    """Demander l'accès (inscription.html)."""

    template_name = 'comptes/inscription.html'
    form_class = InscriptionForm
    success_url = reverse_lazy('comptes:connexion')

    def form_valid(self, form):
        form.save()
        messages.success(self.request,
                         'Demande envoyée ! Tu recevras un e-mail dès qu\'un admin l\'aura validée.')
        return super().form_valid(form)
