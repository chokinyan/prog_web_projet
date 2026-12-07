"""Logique métier de la modération : journal d'audit, file et décisions."""
from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from forum.models import Adhesion, Publication

from .models import EntreeAudit, Signalement


class DecisionRefusee(Exception):
    """La décision demandée ne peut pas s'appliquer ; le message est affichable."""


class JournalAudit:
    """Écrit une ligne dans le journal pour chaque action sensible."""

    @staticmethod
    def noter(request, action, cible):
        """Enregistre qui a fait quoi, sur quel objet et depuis quelle adresse.

        Args:
            request: la requête HTTP de l'acteur.
            action: une valeur de ``EntreeAudit.Action``.
            cible: l'objet visé (publication, utilisateur).
        """
        EntreeAudit.objects.create(
            acteur=request.user,
            action=action,
            cible_type=cible._meta.model_name,
            cible_id=cible.pk,
            adresse_ip=request.META.get('REMOTE_ADDR'),
        )


class FileSignalements:
    """Les publications signalées que cet utilisateur a le droit de traiter."""

    def __init__(self, user):
        self.user = user

    def publications(self, statut):
        """Une ligne par publication, la plus récemment signalée en premier.

        Args:
            statut: une valeur de ``Signalement.Statut``, ou ``'tous'``.

        Returns:
            QuerySet de publications annotées avec ``nb_signalements`` et ``dernier``.
        """
        filtre = None if statut == 'tous' else Q(signalements__statut=statut)
        publications = Publication.objects.all()
        if not self.user.est_admin:
            espaces = self.user.adhesions.filter(
                role_espace=Adhesion.Role.MODERATEUR).values('espace')
            publications = publications.filter(
                Q(comme_sujet__espace__in=espaces)
                | Q(comme_reponse__sujet__espace__in=espaces))
        return (publications
                .annotate(nb_signalements=Count('signalements', filter=filtre),
                          dernier=Max('signalements__signale_le', filter=filtre))
                .filter(nb_signalements__gt=0)
                .order_by('-dernier'))


class Moderateur:
    """Applique les décisions de modération.

    Exemple :
        Moderateur(request).decider(publication, Signalement.Decision.RETIRE)
    """

    DUREE_SUSPENSION = timedelta(days=7)

    def __init__(self, request):
        self.request = request

    @transaction.atomic
    def decider(self, publication, decision):
        """Applique la décision puis clôt les signalements ouverts de la publication.

        Args:
            publication: la publication signalée.
            decision: une valeur de ``Signalement.Decision``.

        Raises:
            PermissionDenied: l'utilisateur ne modère pas cet espace, ou tente de
                suspendre un compte sans être administrateur.
            DecisionRefusee: rien à traiter, ou auteur impossible à suspendre.
        """
        acteur = self.request.user
        if not acteur.peut_moderer(publication.espace_parent):
            raise PermissionDenied
        ouverts = publication.signalements.filter(statut=Signalement.Statut.OUVERT)
        if not ouverts.exists():
            raise DecisionRefusee('Ce signalement a déjà été traité.')

        if decision == Signalement.Decision.RETIRE:
            publication.retirer()
            self._noter(EntreeAudit.Action.PUBLICATION_RETIREE, publication)
        elif decision == Signalement.Decision.AVERTI:
            self._avertir(publication.auteur)
        elif decision == Signalement.Decision.SUSPENDU:
            self.suspendre(publication.auteur)
        else:
            self._noter(EntreeAudit.Action.SIGNALEMENT_CLASSE, publication)

        ouverts.update(statut=Signalement.Statut.TRAITE, decision=decision,
                       traite_par=acteur, traite_le=timezone.now())

    @transaction.atomic
    def suspendre(self, compte):
        """Suspend un compte pour 7 jours. Réservé aux administrateurs."""
        if not self.request.user.est_admin:
            raise PermissionDenied
        if compte.est_admin:
            raise DecisionRefusee('Un compte administrateur ne peut pas être suspendu.')
        if compte.statut == compte.Statut.EN_ATTENTE:
            # Le réactiver plus tard validerait l'inscription sans le dire.
            raise DecisionRefusee("Ce compte n'est pas encore validé.")
        compte.statut = compte.Statut.SUSPENDU
        compte.suspendu_jusqu_au = timezone.now() + self.DUREE_SUSPENSION
        compte.save(update_fields=['statut', 'suspendu_jusqu_au', 'is_active'])
        self._noter(EntreeAudit.Action.SUSPENSION, compte)

    @transaction.atomic
    def reactiver(self, compte):
        """Lève la suspension d'un compte. Réservé aux administrateurs."""
        if not self.request.user.est_admin:
            raise PermissionDenied
        if compte.statut != compte.Statut.SUSPENDU:
            raise DecisionRefusee("Ce compte n'est pas suspendu.")
        compte.statut = compte.Statut.ACTIF
        compte.suspendu_jusqu_au = None
        compte.save(update_fields=['statut', 'suspendu_jusqu_au', 'is_active'])
        self._noter(EntreeAudit.Action.REACTIVATION, compte)

    def _avertir(self, auteur):
        send_mail('Avertissement sur Agora',
                  'Une de tes publications a été signalée et ne respecte pas les règles.',
                  None, [auteur.email])
        self._noter(EntreeAudit.Action.AVERTISSEMENT, auteur)

    def _noter(self, action, cible):
        JournalAudit.noter(self.request, action, cible)
