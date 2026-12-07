"""Vues de modération et d'administration."""
import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import ListView, TemplateView

from forum.models import Adhesion, Espace, Publication, Sujet

from .models import EntreeAudit, Signalement
from .permissions import AdminMixin, ModerationMixin
from .services import DecisionRefusee, FileSignalements, JournalAudit, Moderateur

Utilisateur = get_user_model()


def sujet_de(publication):
    """Renvoie le sujet d'une publication (elle-même, ou celui de la réponse)."""
    objet = publication.concrete
    return objet if isinstance(objet, Sujet) else objet.sujet


class SignalerView(LoginRequiredMixin, View):
    """POST du dialogue « Signaler » : un signalement par personne et par publication."""

    def post(self, request, pk):
        publication = get_object_or_404(Publication, pk=pk, supprime_le__isnull=True)
        sujet = sujet_de(publication)
        if sujet.supprime_le:
            raise Http404
        if not (request.user.est_admin or request.user.est_membre(sujet.espace)):
            raise PermissionDenied

        motif = request.POST.get('motif')
        if motif not in Signalement.Motif.values:
            messages.error(request, 'Choisis un motif.')
            return redirect(sujet)

        _, cree = Signalement.objects.get_or_create(
            publication=publication, emetteur=request.user,
            defaults={'motif': motif, 'commentaire': request.POST.get('detail', '')[:1000]})
        if cree:
            messages.success(request, "Merci ! Les modérateurs de l'espace vont regarder.")
        else:
            messages.info(request, 'Tu avais déjà signalé ce contenu.')
        return redirect(sujet)


class SignalementsView(ModerationMixin, TemplateView):
    """File des signalements à gauche, détail à droite (?p=<id de publication>)."""

    template_name = 'moderation/signalements.html'

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        statut = self.request.GET.get('statut')
        if statut not in (*Signalement.Statut.values, 'tous'):
            statut = Signalement.Statut.OUVERT

        file_moderation = FileSignalements(self.request.user)
        publications = file_moderation.publications(statut)
        choisie = None
        demandee = self.request.GET.get('p', '')
        if demandee.isdecimal():
            choisie = publications.filter(pk=demandee).first()
        choisie = choisie or publications.first()

        contexte.update(
            statut=statut,
            lignes=[self._ligne(publication) for publication in publications],
            nb_ouverts=file_moderation.publications(Signalement.Statut.OUVERT).count(),
        )
        if choisie:
            contexte.update(self._detail(choisie))
        return contexte

    def _ligne(self, publication):
        sujet = sujet_de(publication)
        genre = 'Sujet' if publication.pk == sujet.pk else 'Réponse dans'
        return {
            'pk': publication.pk,
            'titre': f'{genre} « {sujet.titre} »',
            'espace': sujet.espace,
            'motif': publication.signalements.first().get_motif_display(),
            'nb': publication.nb_signalements,
            'dernier': publication.dernier,
        }

    def _detail(self, publication):
        """Contexte du panneau de droite.

        Le nom réel d'un auteur anonyme n'est transmis au template que pour un
        administrateur, et cette consultation est écrite dans le journal.
        """
        user = self.request.user
        identite = None
        if publication.anonyme and user.est_admin:
            identite = publication.auteur
            JournalAudit.noter(self.request, EntreeAudit.Action.IDENTITE_CONSULTEE,
                               publication)
        signalements = publication.signalements.select_related('emetteur', 'traite_par')
        return {
            'choisie': publication,
            'sujet': sujet_de(publication),
            'nom_auteur': 'Étudiant anonyme' if publication.anonyme else str(publication.auteur),
            'identite': identite,
            'signalements': signalements,
            'a_traiter': any(s.statut == Signalement.Statut.OUVERT for s in signalements),
        }


class DecisionView(ModerationMixin, View):
    """POST des boutons de décision."""

    def post(self, request, pk):
        publication = get_object_or_404(Publication, pk=pk)
        decision = request.POST.get('decision')
        if decision not in Signalement.Decision.values:
            messages.error(request, 'Décision inconnue.')
        else:
            try:
                Moderateur(request).decider(publication, decision)
            except DecisionRefusee as refus:
                messages.error(request, str(refus))
            else:
                libelle = Signalement.Decision(decision).label
                messages.success(request, f'Décision enregistrée : {libelle}.')
        return redirect('moderation:signalements')


class TableauDeBordView(AdminMixin, TemplateView):
    """Chiffres clés, activité par espace et inscriptions à valider."""

    template_name = 'moderation/tableau_de_bord.html'

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        il_y_a_7_jours = timezone.now() - timedelta(days=7)
        etudiants = Utilisateur.objects.filter(role_global=Utilisateur.Role.ETUDIANT)
        en_attente = etudiants.filter(statut=Utilisateur.Statut.EN_ATTENTE)
        activite = (Espace.objects
                    .annotate(nb=Count('sujets', filter=Q(sujets__cree_le__gte=il_y_a_7_jours)))
                    .order_by('-nb', 'nom'))

        contexte.update(
            nb_inscrits=etudiants.exclude(statut=Utilisateur.Statut.EN_ATTENTE).count(),
            nouveaux=etudiants.filter(date_joined__gte=il_y_a_7_jours).count(),
            nb_attente=en_attente.count(),
            nb_signalements=FileSignalements(self.request.user)
            .publications(Signalement.Statut.OUVERT).count(),
            nb_sujets=Sujet.objects.filter(cree_le__gte=il_y_a_7_jours).count(),
            activite=activite,
            activite_max=max((espace.nb for espace in activite), default=0) or 1,
            inscriptions=en_attente.order_by('date_joined')
            .prefetch_related('adhesions__espace'),
        )
        return contexte


class ValiderInscriptionsView(AdminMixin, View):
    """POST de « Valider la sélection » : cases name="ids" cochées."""

    def post(self, request):
        ids = [valeur for valeur in request.POST.getlist('ids') if valeur.isdecimal()]
        comptes = Utilisateur.objects.filter(pk__in=ids,
                                             statut=Utilisateur.Statut.EN_ATTENTE)
        total = 0
        for compte in comptes:
            # save() et non update() : c'est save() qui remet is_active à True.
            compte.statut = Utilisateur.Statut.ACTIF
            compte.save()
            JournalAudit.noter(request, EntreeAudit.Action.INSCRIPTION_VALIDEE, compte)
            send_mail('Ton compte Agora est validé', 'Tu peux maintenant te connecter.',
                      None, [compte.email])
            total += 1
        messages.success(request, f'{total} inscription(s) validée(s).')
        return redirect('moderation:tableau')


class UtilisateursView(AdminMixin, ListView):
    """Registre des comptes : recherche ?q=, onglet ?statut=, export ?format=csv."""

    template_name = 'moderation/utilisateurs.html'
    context_object_name = 'utilisateurs'
    paginate_by = 7
    ONGLETS = [
        ('', 'Tous'),
        ('attente', 'En attente'),
        ('moderateur', 'Modérateurs'),
        ('suspendu', 'Suspendus'),
    ]

    def get(self, request, *args, **kwargs):
        if request.GET.get('format') == 'csv':
            return self.exporter_csv()
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        comptes = (Utilisateur.objects.prefetch_related('adhesions__espace')
                   .order_by('last_name', 'first_name', 'pk'))
        recherche = self.request.GET.get('q', '').strip()
        if recherche:
            comptes = comptes.filter(
                Q(first_name__icontains=recherche) | Q(last_name__icontains=recherche)
                | Q(email__icontains=recherche) | Q(espaces__nom__icontains=recherche)
            ).distinct()
        return self._filtrer(comptes, self.request.GET.get('statut', ''))

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        for compte in contexte['utilisateurs']:
            compte.est_moderateur = any(
                adhesion.role_espace == Adhesion.Role.MODERATEUR
                for adhesion in compte.adhesions.all())
        tous = Utilisateur.objects.all()
        contexte.update(
            q=self.request.GET.get('q', ''),
            statut=self.request.GET.get('statut', ''),
            onglets=[(valeur, libelle, self._filtrer(tous, valeur).count())
                     for valeur, libelle in self.ONGLETS],
        )
        return contexte

    def exporter_csv(self):
        """Exporte la liste filtrée avec le module csv de la bibliothèque standard."""
        reponse = HttpResponse(content_type='text/csv; charset=utf-8')
        reponse['Content-Disposition'] = 'attachment; filename="utilisateurs.csv"'
        reponse.write('﻿')    # indique à Excel que le fichier est en UTF-8
        ecrivain = csv.writer(reponse, delimiter=';')
        ecrivain.writerow(['Nom', 'E-mail', 'Rôle', 'Statut', 'Inscription'])
        for compte in self.get_queryset():
            ligne = [str(compte), compte.email, compte.get_role_global_display(),
                     compte.get_statut_display(), str(compte.date_joined.date())]
            ecrivain.writerow([self._neutraliser(cellule) for cellule in ligne])
        return reponse

    @staticmethod
    def _filtrer(comptes, statut):
        if statut == 'moderateur':
            return comptes.filter(
                adhesions__role_espace=Adhesion.Role.MODERATEUR).distinct()
        if statut in Utilisateur.Statut.values:
            return comptes.filter(statut=statut)
        return comptes

    @staticmethod
    def _neutraliser(cellule):
        """Empêche un tableur d'exécuter une cellule comme une formule."""
        return f"'{cellule}" if cellule.startswith(('=', '+', '-', '@')) else cellule


class StatutCompteView(AdminMixin, View):
    """POST « Suspendre » ou « Réactiver » depuis le registre."""

    def post(self, request, pk):
        compte = get_object_or_404(Utilisateur, pk=pk)
        moderateur = Moderateur(request)
        actions = {'suspendre': moderateur.suspendre, 'reactiver': moderateur.reactiver}
        action = actions.get(request.POST.get('action'))
        if action is None:
            messages.error(request, 'Action inconnue.')
        else:
            try:
                action(compte)
            except DecisionRefusee as refus:
                messages.error(request, str(refus))
            else:
                messages.success(request, f'Compte de {compte} mis à jour.')
        return redirect('moderation:utilisateurs')


class JournalView(AdminMixin, ListView):
    """Journal d'audit, du plus récent au plus ancien."""

    template_name = 'moderation/journal.html'
    context_object_name = 'entrees'
    paginate_by = 20

    def get_queryset(self):
        return EntreeAudit.objects.select_related('acteur')
