from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, RedirectView

from comptes.permissions import EspaceMixin
from .forms import ReponseForm, SujetForm
from .models import Cours, Espace, Publication, Reponse, Sujet, Vote


class AccueilView(LoginRequiredMixin, RedirectView):
    def get_redirect_url(self, *args, **kwargs):
        espace = self.request.user.espaces.order_by("nom").first()
        return espace.get_absolute_url() if espace else "/"


class FilView(LoginRequiredMixin, ListView):
    template_name = "forum/fil.html"
    context_object_name = "sujets"
    paginate_by = 20

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.espace = (
            get_object_or_404(Espace, slug=kwargs["slug"])
            if kwargs.get("slug")
            else None
        )
        if self.espace and not (
            request.user.est_admin or request.user.est_membre(self.espace)
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        sujets = (
            Sujet.objects.visibles()
            .select_related("auteur", "cours")
            .avec_compteurs()
        )
        if self.espace:
            sujets = sujets.filter(espace=self.espace)
        elif not self.request.user.est_admin:
            sujets = sujets.filter(espace__in=self.request.user.espaces.all())

        tri = self.request.GET.get("tri", "recents")
        if tri == "populaires":
            sujets = sujets.order_by("-score", "-cree_le")
        elif tri == "sans-reponse":
            sujets = sujets.filter(nb_reponses=0)
        elif tri == "epingles":
            sujets = sujets.filter(epingle=True)
        recherche = self.request.GET.get("q", "").strip()
        if recherche:
            sujets = sujets.filter(
                Q(titre__icontains=recherche) | Q(contenu__icontains=recherche)
            )
        cours_id = self.request.GET.get("cours")
        if cours_id:
            try:
                cours_id = int(cours_id)
            except ValueError:
                sujets = sujets.none()
            else:
                sujets = sujets.filter(cours_id=cours_id)
        if tri == "recents":
            sujets = sujets.order_by("-epingle", "-cree_le")
        return sujets

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        mes_votes = set()
        if self.request.user.is_authenticated:
            mes_votes = set(
                Vote.objects.filter(
                    utilisateur=self.request.user,
                    publication__in=[sujet.pk for sujet in contexte["sujets"]],
                ).values_list("publication_id", flat=True)
            )
        contexte.update(
            espace=self.espace,
            espace_courant=self.espace,
            tri=self.request.GET.get("tri", "recents"),
            form=SujetForm(espace=self.espace) if self.espace else None,
            mes_votes=mes_votes,
            espaces_navigation=(
                Espace.objects.all().order_by("nom")
                if self.request.user.est_admin
                else self.request.user.espaces.order_by("nom")
            ),
        )
        return contexte


class CreerSujetView(EspaceMixin, CreateView):
    form_class = SujetForm
    http_method_names = ["post"]

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["espace"] = self.espace
        return kwargs

    def form_valid(self, form):
        form.instance.espace = self.espace
        form.instance.auteur = self.request.user
        messages.success(self.request, "Sujet publié.")
        sujet = form.save()
        return redirect(sujet.espace)

    def form_invalid(self, form):
        erreurs = " ".join(
            str(erreur)
            for field_errors in form.errors.values()
            for erreur in field_errors
        )
        messages.error(
            self.request,
            f"Le sujet n'a pas pu être publié : {erreurs}",
        )
        return redirect(self.espace)


class SujetView(LoginRequiredMixin, DetailView):
    template_name = "forum/sujet.html"
    context_object_name = "sujet"

    def get_queryset(self):
        return (
            Sujet.objects.visibles()
            .select_related("auteur", "espace", "cours")
            .avec_score()
        )

    def get_object(self, queryset=None):
        sujet = super().get_object(queryset)
        user = self.request.user
        if not (user.est_admin or user.est_membre(sujet.espace)):
            raise PermissionDenied
        Sujet.objects.filter(pk=sujet.pk).update(
            nb_vues=F("nb_vues") + 1
        )
        return sujet

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        reponses = (
            self.object.reponses.visibles()
            .select_related("auteur")
            .avec_score()
            .order_by("-score", "cree_le")
        )
        ids = list(reponses.values_list("pk", flat=True))
        mes_votes = set(
            Vote.objects.filter(
                utilisateur=self.request.user,
                publication_id__in=[self.object.pk, *ids],
            ).values_list("publication_id", flat=True)
        )
        contexte.update(
            reponses=reponses,
            espace_courant=self.object.espace,
            form=ReponseForm(),
            mes_votes=mes_votes,
            dernier_id=max(ids, default=0),
        )
        return contexte


class ValiderReponseView(LoginRequiredMixin, View):
    def post(self, request, pk, reponse_pk):
        sujet = get_object_or_404(Sujet, pk=pk)
        if sujet.auteur != request.user:
            raise PermissionDenied
        sujet.valider(get_object_or_404(Reponse, pk=reponse_pk, sujet=sujet))
        return redirect(sujet)


class SupprimerPublicationView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        publication = get_object_or_404(
            Publication.objects.filter(supprime_le__isnull=True).select_related(
                "auteur"
            ),
            pk=pk,
        )
        if not (request.user.est_admin or publication.auteur_id == request.user.pk):
            raise PermissionDenied

        objet = publication.concrete
        with transaction.atomic():
            if isinstance(objet, Sujet):
                reponses = objet.reponses.visibles()
                Publication.objects.filter(
                    pk__in=reponses.values_list("pk", flat=True)
                ).update(supprime_le=timezone.now())
            else:
                sujet = getattr(objet, "validee_pour", None)
                if sujet is not None:
                    sujet.meilleure_reponse = None
                    sujet.statut = Sujet.Statut.OUVERT
                    sujet.save(update_fields=["meilleure_reponse", "statut"])
            publication.retirer()

        messages.success(request, "Publication supprimée.")
        return redirect(objet.sujet if isinstance(objet, Reponse) else "forum:fil")


def main(request):
    return render(request, "index.html")


def err404(request, exception):
    return render(request, "404.html", status=404)


def err500(request):
    return render(request, "500.html", status=500)
