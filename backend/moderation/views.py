from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views import View

from forum.models import Publication
from .models import Signalement


class SignalerView(LoginRequiredMixin, View):
    """Enregistre le signalement d'une publication."""

    def post(self, request, pk):
        publication = get_object_or_404(
            Publication, pk=pk, supprime_le__isnull=True)
        if not request.user.est_membre(publication.espace_parent):
            raise PermissionDenied

        motif = request.POST.get('motif')
        if motif not in Signalement.Motif.values:
            return JsonResponse({'error': 'Motif invalide.'}, status=400)

        signalement, created = Signalement.objects.get_or_create(
            publication=publication,
            emetteur=request.user,
            defaults={
                'motif': motif,
                'commentaire': request.POST.get('detail', '')[:1000],
            },
        )
        return JsonResponse(
            {'id': signalement.pk, 'created': created},
            status=201 if created else 200,
        )
