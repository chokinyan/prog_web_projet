"""API JSON utilisée par les interactions instantanées du forum."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.timesince import timesince
from django.views import View

from .forms import ReponseForm
from .models import Espace, Notification, Publication, Sujet, Vote


class SerialiseurReponse:
    def __init__(self, lecteur):
        self.lecteur = lecteur

    def __call__(self, reponse):
        return {
            "id": reponse.pk,
            "auteur": reponse.nom_affiche_pour(self.lecteur),
            "anonyme": reponse.anonyme,
            "date": f"il y a {timesince(reponse.cree_le)}",
            "texte": reponse.contenu,
            "score": getattr(reponse, "score", 0),
            "peut_supprimer": (
                self.lecteur.est_admin or reponse.auteur_id == self.lecteur.pk
            ),
            "url_suppression": reverse(
                "forum:supprimer_publication", kwargs={"pk": reponse.pk}
            ),
        }


class ApiMixin(LoginRequiredMixin):
    def handle_no_permission(self):
        return JsonResponse({"erreur": "connexion requise"}, status=401)


class ReponsesApi(ApiMixin, View):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.sujet = get_object_or_404(Sujet.objects.visibles(), pk=kwargs["pk"])
            if not (
                Espace.objects.accessibles_a(request.user)
                .filter(pk=self.sujet.espace_id)
                .exists()
            ):
                return JsonResponse({"erreur": "interdit"}, status=403)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        try:
            depuis = int(request.GET.get("depuis", 0))
        except ValueError:
            depuis = 0
        nouvelles = (
            self.sujet.reponses.visibles()
            .filter(pk__gt=depuis)
            .select_related("auteur")
            .avec_score()
            .order_by("pk")
        )
        serialiser = SerialiseurReponse(request.user)
        donnees = [serialiser(reponse) for reponse in nouvelles]
        return JsonResponse(
            {
                "reponses": donnees,
                "dernier_id": donnees[-1]["id"] if donnees else depuis,
            },
            json_dumps_params={"ensure_ascii": False},
        )

    def post(self, request, pk):
        if self.sujet.verrouille:
            return JsonResponse({"erreur": "sujet verrouillé"}, status=403)
        form = ReponseForm(
            request.POST, utilisateur=request.user, sujet=self.sujet
        )
        if not form.is_valid():
            return JsonResponse({"erreurs": form.errors.get_json_data()}, status=400)
        reponse = form.save(commit=False)
        reponse.sujet = self.sujet
        reponse.save()
        Notification.prevenir(reponse)
        reponse.score = 0
        return JsonResponse(
            SerialiseurReponse(request.user)(reponse),
            status=201,
            json_dumps_params={"ensure_ascii": False},
        )


class VoteApi(ApiMixin, View):
    def post(self, request, pk):
        publication = get_object_or_404(
            Publication, pk=pk, supprime_le__isnull=True
        )
        espace = publication.espace_parent
        if not Espace.objects.accessibles_a(request.user).filter(pk=espace.pk).exists():
            return JsonResponse({"erreur": "interdit"}, status=403)
        if publication.auteur_id == request.user.pk:
            return JsonResponse({"erreur": "interdit"}, status=403)
        vote, cree = Vote.objects.get_or_create(
            utilisateur=request.user, publication=publication
        )
        if not cree:
            vote.delete()
        score = sum(publication.votes.values_list("valeur", flat=True))
        return JsonResponse({"score": score, "a_vote": cree})
