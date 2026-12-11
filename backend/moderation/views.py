"""Vues de modération : signaler, consulter la file, décider."""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import ListView, TemplateView

from comptes.models import Utilisateur
from forum.models import Adhesion, Espace, Publication, Sujet

from .models import EntreeAudit, Signalement
from .permissions import AdminMixin, ModerationMixin
from .services import (
    DecisionImpossible, GestionComptes, JournalAudit, Moderateur,
)


class MargeAdminMixin:
    """Donne à marge-admin.html le nombre de signalements à traiter."""

    def get_context_data(self, **kwargs):
        """Ajoute le nombre de signalements à traiter."""
        contexte = super().get_context_data(**kwargs)
        contexte["nb_a_traiter"] = Moderateur(self.request).nb_a_traiter()
        return contexte


def decrire(comptes):
    """Ajoute à chaque compte ce que les tableaux affichent.

    Les adhésions doivent être préchargées (``adhesions__espace``).
    """
    for compte in comptes:
        adhesions = compte.adhesions.all()
        compte.noms_espaces = ", ".join(a.espace.nom for a in adhesions)
        compte.est_modo = any(
            a.role_espace == Adhesion.Role.MODERATEUR for a in adhesions
        )
    return comptes


class TableauDeBordView(AdminMixin, MargeAdminMixin, TemplateView):
    """Les chiffres du moment et les inscriptions à valider."""

    template_name = "admin-tableau-de-bord.html"
    NB_INSCRIPTIONS = 10
    NB_ESPACES = 5

    def get_context_data(self, **kwargs):
        """Compteurs, inscriptions en attente et journal."""
        contexte = super().get_context_data(**kwargs)
        il_y_a_7_jours = timezone.now() - timedelta(days=7)
        il_y_a_14_jours = timezone.now() - timedelta(days=14)

        inscrits = Utilisateur.objects.filter(
            role_global=Utilisateur.Role.ETUDIANT
        ).exclude(statut=Utilisateur.Statut.EN_ATTENTE)
        attente = (
            Utilisateur.objects.filter(statut=Utilisateur.Statut.EN_ATTENTE)
            .order_by("date_joined")
        )
        sujets = Sujet.objects.filter(supprime_le__isnull=True)

        espaces = list(
            Espace.objects.annotate(
                nb=Count(
                    "sujets",
                    filter=Q(
                        sujets__cree_le__gte=il_y_a_7_jours,
                        sujets__supprime_le__isnull=True,
                    ),
                )
            ).order_by("-nb", "nom")[: self.NB_ESPACES]
        )

        contexte.update(
            nb_inscrits=inscrits.count(),
            nb_nouveaux=inscrits.filter(date_joined__gte=il_y_a_7_jours).count(),
            nb_attente=attente.count(),
            plus_ancienne=attente.first(),
            inscriptions=decrire(
                list(attente.prefetch_related("adhesions__espace")[: self.NB_INSCRIPTIONS])
            ),
            nb_sujets=sujets.filter(cree_le__gte=il_y_a_7_jours).count(),
            nb_sujets_avant=sujets.filter(
                cree_le__gte=il_y_a_14_jours, cree_le__lt=il_y_a_7_jours
            ).count(),
            activite=espaces,
            # Longueur de la plus grande barre (jamais 0 : le CSS divise par elle).
            activite_max=max([e.nb for e in espaces] + [1]),
        )
        return contexte


class UtilisateursView(AdminMixin, MargeAdminMixin, ListView):
    """La liste des comptes. Paramètres : ?statut=…, ?q=… et ?page=…"""

    template_name = "admin-utilisateurs.html"
    context_object_name = "comptes"
    paginate_by = 20
    ONGLETS = {
        "": "Tous",
        "attente": "En attente",
        "moderateur": "Modérateurs",
        "suspendu": "Suspendus",
    }

    @staticmethod
    def critere(statut):
        """Le filtre d'un onglet."""
        if statut == "attente":
            return Q(statut=Utilisateur.Statut.EN_ATTENTE)
        if statut == "moderateur":
            return Q(adhesions__role_espace=Adhesion.Role.MODERATEUR)
        if statut == "suspendu":
            # Une suspension dont la date est passée ne compte plus.
            return Q(statut=Utilisateur.Statut.SUSPENDU) & (
                Q(suspendu_jusqu_au__isnull=True)
                | Q(suspendu_jusqu_au__gt=timezone.now())
            )
        return Q()

    @property
    def statut(self):
        """Onglet choisi dans l'adresse ; « Tous » si inconnu."""
        statut = self.request.GET.get("statut", "")
        return statut if statut in self.ONGLETS else ""

    def get_queryset(self):
        """Comptes de l'onglet qui correspondent à la recherche."""
        comptes = Utilisateur.objects.filter(self.critere(self.statut))
        # Chaque mot cherché doit être dans le prénom, le nom ou l'adresse.
        for mot in self.request.GET.get("q", "").split():
            comptes = comptes.filter(
                Q(first_name__icontains=mot)
                | Q(last_name__icontains=mot)
                | Q(email__icontains=mot)
            )
        return (
            comptes.distinct()
            .order_by("last_name", "first_name", "email")
            .prefetch_related("adhesions__espace")
        )

    def get_context_data(self, **kwargs):
        """Onglets, recherche et description de chaque compte."""
        contexte = super().get_context_data(**kwargs)
        decrire(contexte["comptes"])
        contexte.update(
            statut=self.statut,
            recherche=self.request.GET.get("q", ""),
            nb_comptes=Utilisateur.objects.count(),
            onglets=[
                (code, libelle,
                 Utilisateur.objects.filter(self.critere(code)).distinct().count())
                for code, libelle in self.ONGLETS.items()
            ],
        )
        return contexte


class ActionComptesView(AdminMixin, View):
    """POST : valider, refuser, suspendre ou réactiver un ou plusieurs comptes."""

    ACTIONS = {
        "valider": "Compte validé",
        "refuser": "Demande refusée",
        "suspendre": "Compte suspendu 7 jours",
        "reactiver": "Compte réactivé",
    }

    def post(self, request):
        """Applique l'action à chaque compte coché."""
        action = request.POST.get("action")
        numeros = [n for n in request.POST.getlist("compte") if n.isdigit()]
        if action not in self.ACTIONS:
            messages.error(request, "Action inconnue.")
        elif not numeros:
            messages.error(request, "Aucun compte choisi.")
        else:
            # « valider » appelle GestionComptes.valider, etc.
            agir = getattr(GestionComptes(request), action)
            for compte in Utilisateur.objects.filter(pk__in=numeros):
                nom = str(compte)
                try:
                    agir(compte)
                except DecisionImpossible as refus:
                    messages.error(request, str(refus))
                else:
                    messages.success(request, f"{self.ACTIONS[action]} : {nom}.")
        return redirect(self.page_de_retour())

    def page_de_retour(self):
        """La page d'où vient le formulaire, si elle est bien sur ce site."""
        retour = self.request.POST.get("retour", "")
        if url_has_allowed_host_and_scheme(
            retour,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return retour
        return reverse("moderation:utilisateurs")


class SignalerView(LoginRequiredMixin, View):
    """Enregistre le signalement d'une publication."""

    def post(self, request, pk):
        """Un signalement par personne et par publication, puis retour au sujet."""
        publication = get_object_or_404(
            Publication, pk=pk, supprime_le__isnull=True)
        sujet = publication.sujet_parent
        if not Espace.objects.accessibles_a(request.user).filter(pk=sujet.espace_id).exists():
            raise PermissionDenied

        motif = request.POST.get('motif')
        if motif not in Signalement.Motif.values:
            messages.error(request, 'Choisis un motif.')
        else:
            Signalement.objects.get_or_create(
                publication=publication,
                emetteur=request.user,
                defaults={
                    'motif': motif,
                    'commentaire': request.POST.get('detail', '')[:1000],
                },
            )
            messages.success(request, 'Merci ! Les modérateurs vont regarder.')
        return redirect(sujet)


class SignalementsView(ModerationMixin, MargeAdminMixin, TemplateView):
    """La file des signalements (à gauche) et le détail choisi (à droite).

    Paramètres : ?statut=ouvert|traite|tous et ?p=<id de la publication>.
    """

    template_name = 'admin-signalements.html'
    ONGLETS = {'ouvert': 'Ouverts', 'traite': 'Traités', 'tous': 'Tous'}

    @property
    def statut(self):
        """Onglet demandé ; « ouvert » par défaut."""
        statut = self.request.GET.get('statut', '')
        return statut if statut in self.ONGLETS else 'ouvert'

    def file_d_attente(self, moderateur):
        """Publications signalées, la plus récemment signalée en premier."""
        critere = Q(signalements__statut=self.statut) if self.statut != 'tous' else Q()
        file = list(
            moderateur.publications()
            .annotate(
                nb_signalements=Count('signalements', filter=critere or None),
                dernier=Max('signalements__signale_le', filter=critere or None),
            )
            .filter(nb_signalements__gt=0, dernier__isnull=False)
            .select_related('auteur')
            .prefetch_related('signalements__emetteur')
            .order_by('-dernier')[:50]
        )
        for publication in file:
            publication.le_sujet = publication.sujet_parent
            publication.est_sujet = isinstance(publication.concrete, Sujet)
            publication.motifs = [
                s for s in publication.signalements.all()
                if self.statut in ('tous', s.statut)
            ]
        return file

    def get_context_data(self, **kwargs):
        """Ajoute la file, la publication choisie et les décisions permises."""
        contexte = super().get_context_data(**kwargs)
        moderateur = Moderateur(self.request)
        file = self.file_d_attente(moderateur)
        demandee = self.request.GET.get('p')
        choisie = next(
            (p for p in file if str(p.pk) == demandee), file[0] if file else None
        )
        if choisie:
            contexte['ouvert'] = any(
                s.statut == Signalement.Statut.OUVERT
                for s in choisie.signalements.all()
            )
            # L'identité d'un anonyme n'est montrée que sur demande, et notée.
            if (choisie.anonyme and self.request.user.est_admin
                    and self.request.GET.get('identite')):
                JournalAudit.noter(
                    self.request, EntreeAudit.Action.IDENTITE_CONSULTEE, choisie)
                contexte['identite'] = choisie.auteur
        contexte.update(
            file=file,
            choisie=choisie,
            statut=self.statut,
            onglets=self.ONGLETS.items(),
            decisions=[d.value for d in moderateur.decisions_possibles()],
        )
        return contexte


class DecisionView(ModerationMixin, View):
    """POST des boutons « Retirer », « Avertir », « Suspendre », « Classer »."""

    def post(self, request, pk):
        """Applique la décision à une publication signalée."""
        moderateur = Moderateur(request)
        # 404 pour une publication d'un espace qu'on ne modère pas.
        publication = get_object_or_404(moderateur.publications(), pk=pk)
        decision = request.POST.get('decision')
        if decision not in Signalement.Decision.values:
            messages.error(request, 'Décision inconnue.')
        elif decision not in moderateur.decisions_possibles():
            raise PermissionDenied
        else:
            try:
                moderateur.decider(publication, decision)
            except DecisionImpossible as refus:
                messages.error(request, str(refus))
            else:
                libelle = Signalement.Decision(decision).label
                messages.success(request, f'Décision enregistrée : {libelle}.')
        return redirect(f"{reverse('moderation:signalements')}?p={publication.pk}&statut=tous")
