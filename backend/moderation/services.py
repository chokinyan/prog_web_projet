"""Règles de la modération : journal d'audit et décisions.

Les vues lisent la requête et affichent ; tout ce qui modifie la base est ici.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from comptes.models import Utilisateur
from forum.models import Adhesion, Espace, Notification, Publication, Sujet

from .models import EntreeAudit, Signalement


class JournalAudit:
    """Garde la trace de chaque action sensible."""

    @staticmethod
    def noter(request, action, cible):
        """Écrit « qui a fait quoi, sur quoi, d'où » dans le journal."""
        EntreeAudit.objects.create(
            acteur=request.user,
            action=action,
            cible_type=cible._meta.model_name,
            cible_id=cible.pk,
            adresse_ip=request.META.get("REMOTE_ADDR"),
        )


class DecisionImpossible(Exception):
    """Décision refusée ; son message est affiché au modérateur."""


class GestionComptes:
    """Ce qu'un administrateur fait sur les comptes des autres."""

    DUREE_SUSPENSION = timedelta(days=7)

    def __init__(self, request):
        self.request = request

    def valider(self, compte):
        """Accepte une demande d'inscription : la personne peut se connecter."""
        self._exiger_en_attente(compte)
        compte.statut = Utilisateur.Statut.ACTIF
        compte.save(update_fields=["statut", "is_active"])
        JournalAudit.noter(
            self.request, EntreeAudit.Action.INSCRIPTION_VALIDEE, compte
        )

    def refuser(self, compte):
        """Supprime une demande d'inscription (le compte n'a encore rien publié)."""
        self._exiger_en_attente(compte)
        # Noté avant la suppression : après, le compte n'a plus de numéro.
        JournalAudit.noter(
            self.request, EntreeAudit.Action.INSCRIPTION_REFUSEE, compte
        )
        compte.delete()

    def suspendre(self, compte):
        """Suspend le compte 7 jours ; le middleware ferme ses sessions."""
        if compte.est_admin:
            raise DecisionImpossible("On ne peut pas suspendre un administrateur.")
        if compte.statut == Utilisateur.Statut.EN_ATTENTE:
            raise DecisionImpossible("Ce compte n'est pas encore validé.")
        compte.statut = Utilisateur.Statut.SUSPENDU
        compte.suspendu_jusqu_au = timezone.now() + self.DUREE_SUSPENSION
        compte.save(update_fields=["statut", "suspendu_jusqu_au", "is_active"])
        JournalAudit.noter(self.request, EntreeAudit.Action.SUSPENSION, compte)

    def reactiver(self, compte):
        """Lève une suspension avant son terme."""
        if not compte.est_suspendu:
            raise DecisionImpossible("Ce compte n'est pas suspendu.")
        compte.statut = Utilisateur.Statut.ACTIF
        compte.suspendu_jusqu_au = None
        compte.save(update_fields=["statut", "suspendu_jusqu_au", "is_active"])
        JournalAudit.noter(self.request, EntreeAudit.Action.REACTIVATION, compte)

    @staticmethod
    def _exiger_en_attente(compte):
        """Refuse de décider deux fois d'une inscription."""
        if compte.statut != Utilisateur.Statut.EN_ATTENTE:
            raise DecisionImpossible(f"{compte} n'est plus en attente.")


class Moderateur:
    """Ce qu'un administrateur ou un modérateur d'espace peut voir et décider."""

    def __init__(self, request):
        self.request = request
        self.utilisateur = request.user

    def espaces(self):
        """Tous les espaces pour un admin, sinon ceux qu'on modère."""
        if self.utilisateur.est_admin:
            return Espace.objects.all()
        return Espace.objects.filter(
            adhesions__utilisateur=self.utilisateur,
            adhesions__role_espace=Adhesion.Role.MODERATEUR,
        )

    def publications(self):
        """Sujets et réponses de ces espaces."""
        espaces = self.espaces()
        return Publication.objects.filter(
            Q(comme_sujet__espace__in=espaces)
            | Q(comme_reponse__sujet__espace__in=espaces)
        )

    def nb_a_traiter(self):
        """Nombre de publications qui ont au moins un signalement ouvert."""
        return (
            self.publications()
            .filter(signalements__statut=Signalement.Statut.OUVERT)
            .distinct()
            .count()
        )

    def decisions_possibles(self):
        """Seul un administrateur peut suspendre un compte."""
        decisions = list(Signalement.Decision)
        if not self.utilisateur.est_admin:
            decisions.remove(Signalement.Decision.SUSPENDU)
        return decisions

    @transaction.atomic
    def decider(self, publication, decision):
        """Applique la décision et clôt les signalements ouverts de la publication.

        ``atomic`` : si une étape échoue, rien n'est enregistré.
        """
        ouverts = publication.signalements.filter(statut=Signalement.Statut.OUVERT)
        if not ouverts.exists():
            raise DecisionImpossible("Ce signalement a déjà été traité.")

        if decision == Signalement.Decision.RETIRE:
            self._retirer(publication)
        elif decision == Signalement.Decision.AVERTI:
            self._avertir(publication)
        elif decision == Signalement.Decision.SUSPENDU:
            GestionComptes(self.request).suspendre(publication.auteur)
            self._retirer(publication)
        else:
            JournalAudit.noter(
                self.request, EntreeAudit.Action.SIGNALEMENT_CLASSE, publication
            )

        ouverts.update(
            statut=Signalement.Statut.TRAITE,
            decision=decision,
            traite_par=self.utilisateur,
            traite_le=timezone.now(),
        )

    def _retirer(self, publication):
        """Cache la publication (sans la détruire)."""
        publication.retirer()
        JournalAudit.noter(
            self.request, EntreeAudit.Action.PUBLICATION_RETIREE, publication
        )

    def _avertir(self, publication):
        """Envoie une notification d'avertissement à l'auteur."""
        Notification.objects.create(
            destinataire=publication.auteur, publication_avertie=publication
        )
        JournalAudit.noter(
            self.request, EntreeAudit.Action.AVERTISSEMENT, publication.auteur
        )
