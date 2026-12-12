<<<<<<< HEAD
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
=======
"""Vues du forum : fil, page d'un sujet, réponses, votes et notifications."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Max, Q, Sum
from django.http import Http404, HttpResponseServerError, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.timesince import timesince
from django.views import View
from django.views.generic import FormView, TemplateView, UpdateView

from moderation.models import Signalement

from .forms import (
    ReponseForm, ReponseModificationForm, SujetForm, SujetModificationForm,
)
from .models import (
    Cours, Espace, Notification, Publication, Reponse, Sujet, Vote,
)
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906


def main(request):
    """Page d'accueil publique."""
    return render(request, "index.html")


<<<<<<< HEAD
=======
class InformationsView(TemplateView):
    """Mentions légales et confidentialité (page publique)."""

    template_name = "informations.html"


def sujets_lisibles(utilisateur):
    """Sujets non retirés des espaces accessibles à ce compte, avec leurs compteurs."""
    return (
        Sujet.objects.visibles()
        .avec_compteurs()
        .filter(espace__in=Espace.objects.accessibles_a(utilisateur))
    )


class MargeMixin:
    """Prépare les données de la marge (gabarit marge.html)."""

    def contexte_marge(self, espace):
        """Espaces du compte et cours de ``espace`` (de tous si ``espace`` est None)."""
        espaces = Espace.objects.accessibles_a(self.request.user).order_by("nom")
        cours = Cours.objects.filter(
            espace__in=[espace] if espace else espaces
        ).order_by("intitule")
        return {
            "espace": espace,
            "espaces": espaces,
            "liste_cours": cours,
            "modere": self.request.user.est_moderateur,
        }


class FilView(LoginRequiredMixin, MargeMixin, FormView):
    """Fil des sujets (avec ses filtres) et création d'un sujet.

    GET affiche le fil, POST publie le sujet écrit dans la boîte de dialogue.
    Adresses : /fil/ (tout) et /espaces/<slug>/ (une seule formation).
    """

    template_name = "fil.html"
    form_class = SujetForm

    # Onglets du fil : valeur de ?filtre= → texte affiché.
    FILTRES = {
        "recents": "Récents",
        "miens": "Mes sujets",
        "autres": "Les autres",
        "populaires": "Populaires",
        "sans-reponse": "Sans réponse",
        "epingles": "Épinglés",
    }

    @cached_property
    def espace(self):
        """Espace de l'adresse /espaces/<slug>/, ou None sur /fil/."""
        if "slug" not in self.kwargs:
            return None
        return get_object_or_404(
            Espace.objects.accessibles_a(self.request.user), slug=self.kwargs["slug"]
        )

    @property
    def filtre(self):
        """Onglet demandé ; « recents » si le paramètre est absent ou inconnu."""
        filtre = self.request.GET.get("filtre", "")
        return filtre if filtre in self.FILTRES else "recents"

    @property
    def cours_choisi(self):
        """Identifiant du cours demandé par ?cours=, ou None."""
        valeur = self.request.GET.get("cours", "")
        return int(valeur) if valeur.isdecimal() and len(valeur) < 10 else None

    def sujets(self):
        """Sujets à afficher, selon l'espace, le cours, la recherche et l'onglet."""
        utilisateur = self.request.user
        sujets = (
            Sujet.objects.visibles()
            .filter(espace__in=Espace.objects.accessibles_a(utilisateur))
            .avec_compteurs()
            .avec_mon_vote(utilisateur)
            .select_related("auteur", "cours", "espace")
        )
        if self.espace:
            sujets = sujets.filter(espace=self.espace)
        if self.cours_choisi:
            sujets = sujets.filter(cours_id=self.cours_choisi)

        recherche = self.request.GET.get("q", "").strip()
        if recherche:
            # Titre et texte seulement : chercher par auteur trahirait les anonymes.
            sujets = sujets.filter(
                Q(titre__icontains=recherche) | Q(contenu__icontains=recherche)
            )

        if self.filtre == "miens":
            sujets = sujets.filter(auteur=utilisateur)
        elif self.filtre == "autres":
            sujets = sujets.exclude(auteur=utilisateur)
        elif self.filtre == "sans-reponse":
            sujets = sujets.filter(nb_reponses=0)
        elif self.filtre == "epingles":
            sujets = sujets.filter(epingle=True)

        premier = "-score" if self.filtre == "populaires" else "-epingle"
        return sujets.order_by(premier, "-cree_le")

    def get_context_data(self, **kwargs):
        """Ajoute au gabarit les sujets et ce qu'il faut pour la marge et les onglets."""
        contexte = super().get_context_data(**kwargs)
        contexte.update(
            self.contexte_marge(self.espace),
            sujets=self.sujets(),
            filtres=self.FILTRES.items(),
            filtre=self.filtre,
            cours_choisi=self.cours_choisi,
        )
        return contexte

    def get_form_kwargs(self):
        """Donne au formulaire le compte connecté."""
        return {**super().get_form_kwargs(), "utilisateur": self.request.user}

    def get_initial(self):
        """Présélectionne la formation de la page affichée."""
        return {"espace": self.espace}

    def form_valid(self, form):
        """Enregistre le sujet puis ouvre sa page (pas de double envoi au F5)."""
        return redirect(form.save())


class SujetView(LoginRequiredMixin, MargeMixin, FormView):
    """Un sujet et ses réponses (GET), et l'envoi d'une réponse (POST)."""

    template_name = "sujet.html"
    form_class = ReponseForm

    @cached_property
    def sujet(self):
        """Sujet de l'adresse /sujets/<pk>/ (404 s'il est inaccessible), ou None."""
        if "pk" not in self.kwargs:
            return None
        return get_object_or_404(
            sujets_lisibles(self.request.user).avec_mon_vote(self.request.user),
            pk=self.kwargs["pk"],
        )

    def get(self, request, *args, **kwargs):
        """Compte la visite avant d'afficher la page."""
        if self.sujet:
            self.compter_la_vue()
        return super().get(request, *args, **kwargs)

    def compter_la_vue(self):
        """Une vue par personne et par connexion ; l'auteur ne compte pas."""
        deja_vus = self.request.session.get("sujets_vus", [])
        if self.sujet.auteur_id == self.request.user.pk or self.sujet.pk in deja_vus:
            return
        self.sujet.compter_une_vue()
        self.request.session["sujets_vus"] = [*deja_vus, self.sujet.pk]

    def get_context_data(self, **kwargs):
        """Ajoute le sujet, ses réponses, les sujets proches et la marge."""
        contexte = super().get_context_data(**kwargs)
        sujet = self.sujet
        if sujet:
            utilisateur = self.request.user
            reponses = (
                sujet.reponses.visibles()
                .avec_score()
                .avec_mon_vote(utilisateur)
                .select_related("auteur")
            )
            contexte["reponses"] = reponses
            contexte["suivi"] = sujet.suiveurs.filter(pk=utilisateur.pk).exists()
            # Le script demandera au serveur les réponses arrivées après celle-ci.
            contexte["dernier_id"] = reponses.aggregate(dernier=Max("pk"))["dernier"] or 0
            contexte["sujets_proches"] = (
                sujets_lisibles(utilisateur)
                .filter(espace=sujet.espace)
                .exclude(pk=sujet.pk)
                .order_by("-cree_le")[:3]
            )
            # Lire la page, c'est avoir vu les réponses.
            Notification.objects.filter(
                Q(reponse__sujet=sujet)
                | Q(publication_avertie=sujet)
                | Q(publication_avertie__comme_reponse__sujet=sujet),
                destinataire=utilisateur,
            ).marquer_lues()
        espace = sujet.espace if sujet else None
        contexte.update(self.contexte_marge(espace), sujet=sujet)
        # Depuis cette page, un clic sur un cours ramène au fil.
        contexte["base_fil"] = espace.get_absolute_url() if espace else reverse("forum:fil")
        return contexte

    def get_form_kwargs(self):
        """Donne au formulaire l'auteur et le sujet."""
        return {
            **super().get_form_kwargs(),
            "utilisateur": self.request.user,
            "sujet": self.sujet,
        }

    def post(self, request, *args, **kwargs):
        """Pas de réponse sans sujet ni sur un sujet verrouillé."""
        if not self.sujet:
            raise Http404
        if self.sujet.verrouille:
            raise PermissionDenied
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        """Enregistre la réponse, prévient les participants, revient sur la page."""
        reponse = form.save()
        Notification.prevenir(reponse)
        return redirect(f"{self.sujet.get_absolute_url()}#reponse-{reponse.pk}")


class ReponsesView(LoginRequiredMixin, View):
    """Réponses arrivées depuis la dernière connue, en JSON (rafraîchissement)."""

    def get(self, request, pk):
        """GET : les réponses publiées après le numéro « depuis »."""
        sujet = get_object_or_404(sujets_lisibles(request.user), pk=pk)
        depuis = request.GET.get("depuis", "")
        depuis = int(depuis) if depuis.isdecimal() and len(depuis) < 10 else 0
        reponses = (
            sujet.reponses.visibles()
            .avec_score()
            .avec_mon_vote(request.user)
            .select_related("auteur")
            .filter(pk__gt=depuis)
            .order_by("pk")
        )
        donnees = [
            {
                "id": reponse.pk,
                # Le vrai nom d'un anonyme ne part jamais chez un étudiant.
                "auteur": reponse.nom_affiche_pour(request.user),
                "anonyme": reponse.anonyme and not request.user.est_admin,
                "date": f"il y a {timesince(reponse.cree_le)}",
                "texte": reponse.contenu.replace("\r\n", "\n"),
                "score": reponse.score,
                "a_vote": reponse.a_vote,
                "mienne": reponse.auteur_id == request.user.pk,
                "voter": reverse("forum:voter", args=[reponse.pk]),
                "signaler": reverse("moderation:signaler", args=[reponse.pk]),
                # Lien proposé à l'auteur seulement ("" sinon).
                "modifier": reverse("forum:modifier", args=[reponse.pk])
                if reponse.auteur_id == request.user.pk and not sujet.verrouille
                else "",
            }
            for reponse in reponses
        ]
        Notification.objects.filter(
            destinataire=request.user, reponse__in=[d["id"] for d in donnees]
        ).marquer_lues()
        return JsonResponse({"reponses": donnees})


class VoterView(LoginRequiredMixin, View):
    """Flèche de vote : pose ou retire le vote et renvoie le score en JSON."""

    def post(self, request, pk):
        """Ajoute le vote, ou le retire s'il existait."""
        publication = get_object_or_404(Publication, pk=pk, supprime_le__isnull=True)
        # 404 aussi si le sujet est retiré ou hors de ses espaces.
        get_object_or_404(
            sujets_lisibles(request.user), pk=publication.sujet_parent.pk
        )
        if publication.auteur_id == request.user.pk:
            raise PermissionDenied  # on ne vote pas pour soi
        a_vote = Vote.basculer(request.user, publication)
        score = publication.votes.aggregate(total=Sum("valeur"))["total"] or 0
        return JsonResponse({"score": score, "a_vote": a_vote})


class SuivreView(LoginRequiredMixin, View):
    """POST : suivre un sujet, ou arrêter de le suivre."""

    def post(self, request, pk):
        """Suit le sujet, ou arrête de le suivre."""
        sujet = get_object_or_404(sujets_lisibles(request.user), pk=pk)
        if sujet.basculer_suivi(request.user):
            messages.success(request, "Tu suis ce sujet : tu seras prévenu des réponses.")
        else:
            messages.success(request, "Tu ne suis plus ce sujet.")
        return redirect(sujet)


class MeilleureReponseView(LoginRequiredMixin, View):
    """POST : l'auteur du sujet choisit (ou retire) la meilleure réponse."""

    def post(self, request, pk):
        """Réservé à l'auteur du sujet ; un second clic annule."""
        reponse = get_object_or_404(Reponse, pk=pk, supprime_le__isnull=True)
        sujet = get_object_or_404(sujets_lisibles(request.user), pk=reponse.sujet_id)
        if sujet.auteur_id != request.user.pk or sujet.verrouille:
            raise PermissionDenied
        if sujet.meilleure_reponse_id == reponse.pk:
            sujet.annuler_validation()
        else:
            sujet.valider(reponse)
        return redirect(f"{sujet.get_absolute_url()}#reponse-{reponse.pk}")


class MaPublicationMixin(LoginRequiredMixin):
    """Le sujet ou la réponse de l'adresse, pour son auteur seulement."""

    @cached_property
    def publication(self):
        """404 si retiré ou inaccessible, 403 si ce n'est pas le sien."""
        publication = get_object_or_404(
            Publication, pk=self.kwargs["pk"], supprime_le__isnull=True
        )
        get_object_or_404(
            sujets_lisibles(self.request.user), pk=publication.sujet_parent.pk
        )
        if (
            publication.auteur_id != self.request.user.pk
            or publication.sujet_parent.verrouille
        ):
            raise PermissionDenied
        return publication.concrete

    def adresse_de_la_publication(self):
        """La page du sujet, à la hauteur de la réponse s'il y a lieu."""
        publication = self.publication
        if isinstance(publication, Sujet):
            return publication.get_absolute_url()
        return f"{publication.sujet.get_absolute_url()}#reponse-{publication.pk}"


class ModifierView(MaPublicationMixin, MargeMixin, UpdateView):
    """Modifier son sujet ou sa réponse."""

    template_name = "modifier.html"

    def get_object(self, queryset=None):
        """La publication de l'adresse, déjà vérifiée."""
        return self.publication

    def get_form_class(self):
        """Formulaire du sujet ou de la réponse."""
        if isinstance(self.publication, Sujet):
            return SujetModificationForm
        return ReponseModificationForm

    def refus_si_signalee(self):
        """Un message signalé ne change plus tant qu'il n'a pas été examiné."""
        signalee = self.publication.signalements.filter(
            statut=Signalement.Statut.OUVERT
        ).exists()
        if not signalee:
            return None
        messages.error(
            self.request,
            "Ce message est signalé : tu pourras le modifier après la modération.",
        )
        return redirect(self.adresse_de_la_publication())

    def get(self, request, *args, **kwargs):
        # La connexion est déjà vérifiée par dispatch (LoginRequiredMixin).
        """Affiche le formulaire, sauf si le message est signalé."""
        return self.refus_si_signalee() or super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Enregistre, sauf si le message est signalé."""
        return self.refus_si_signalee() or super().post(request, *args, **kwargs)

    def form_valid(self, form):
        """Note la date seulement si le texte a changé."""
        if form.has_changed():
            form.instance.edite_le = timezone.now()
            form.save()
            messages.success(self.request, "Message modifié.")
        return redirect(self.adresse_de_la_publication())

    def get_context_data(self, **kwargs):
        """Ajoute le sujet et la marge à la page."""
        sujet = self.publication.sujet_parent
        contexte = super().get_context_data(**kwargs)
        contexte.update(
            self.contexte_marge(sujet.espace),
            base_fil=sujet.espace.get_absolute_url(),
            sujet=sujet,
            publication=self.publication,
            est_sujet=isinstance(self.publication, Sujet),
            retour=self.adresse_de_la_publication(),
        )
        return contexte


class SupprimerView(MaPublicationMixin, View):
    """POST : l'auteur retire son sujet ou sa réponse."""

    def post(self, request, pk):
        """Retire la publication et revient à la page précédente utile."""
        publication = self.publication
        publication.retirer()
        if isinstance(publication, Sujet):
            messages.success(request, "Sujet supprimé.")
            return redirect(publication.espace.get_absolute_url())
        messages.success(request, "Réponse supprimée.")
        return redirect(publication.sujet)


class NotificationsView(LoginRequiredMixin, MargeMixin, TemplateView):
    """Liste des notifications ; le POST les marque toutes comme lues."""

    template_name = "notifications.html"

    def get_context_data(self, **kwargs):
        """Les 50 notifications les plus récentes."""
        contexte = super().get_context_data(**kwargs)
        contexte.update(
            self.contexte_marge(None),
            base_fil=reverse("forum:fil"),
            notifications=Notification.objects.visibles_par(self.request.user)
            .select_related("reponse__auteur", "reponse__sujet", "publication_avertie")[:50],
        )
        return contexte

    def post(self, request):
        """« Tout marquer comme lu »."""
        Notification.objects.filter(destinataire=request.user).marquer_lues()
        return redirect("forum:notifications")


>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
def err404(request, exception):
    """Page « introuvable »."""
    return render(request, "404.html", status=404)


def err500(request):
    """Page « erreur du serveur ».

    Rendue sans la requête : si la base est en panne, les gabarits ne doivent pas
    chercher le compte connecté.
    """
    return HttpResponseServerError(render_to_string("500.html"))
