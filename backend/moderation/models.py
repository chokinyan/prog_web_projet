"""Signalements et journal d'audit."""
from django.conf import settings
from django.db import models


class Signalement(models.Model):
    """Un utilisateur signale une publication (MCD : SIGNALEMENT)."""

    class Motif(models.TextChoices):
        CORRIGE = 'corrige', 'Corrigé non autorisé'
        HARCELEMENT = 'harcelement', 'Harcèlement'
        SPAM = 'spam', 'Spam'
        HORS_SUJET = 'hors-sujet', 'Hors-sujet'
        DONNEES = 'donnees', 'Données perso.'

    class Statut(models.TextChoices):
        OUVERT = 'ouvert', 'Ouvert'
        TRAITE = 'traite', 'Traité'

    class Decision(models.TextChoices):
        RETIRE = 'retire', 'Post retiré'
        AVERTI = 'averti', 'Auteur averti'
        SUSPENDU = 'suspendu', 'Auteur suspendu 7 jours'
        CLASSE = 'classe', 'Classé sans suite'

    publication = models.ForeignKey('forum.Publication', on_delete=models.CASCADE,
                                    related_name='signalements')
    emetteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                 related_name='signalements_emis')
    traite_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL,
                                   related_name='signalements_traites')
    motif = models.CharField(max_length=20, choices=Motif.choices)
    commentaire = models.TextField(blank=True)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.OUVERT)
    signale_le = models.DateTimeField(auto_now_add=True)
    traite_le = models.DateTimeField(null=True, blank=True)
    decision = models.CharField(max_length=10, choices=Decision.choices, blank=True)

    class Meta:
        ordering = ['-signale_le']
        constraints = [models.UniqueConstraint(fields=['publication', 'emetteur'],
                                               name='un_signalement_par_personne')]

    def __str__(self):
        return f'Signalement n° {self.pk} ({self.get_motif_display()})'


class EntreeAudit(models.Model):
    """Trace d'une action sensible (MCD : ENTRÉE_AUDIT)."""

    class Action(models.TextChoices):
        IDENTITE_CONSULTEE = 'identite', "Consultation de l'identité d'un anonyme"
        PUBLICATION_RETIREE = 'retrait', 'Publication retirée'
        AVERTISSEMENT = 'avertissement', 'Avertissement'
        SUSPENSION = 'suspension', 'Suspension'
        REACTIVATION = 'reactivation', 'Compte réactivé'
        INSCRIPTION_VALIDEE = 'validation', 'Inscription validée'
        SIGNALEMENT_CLASSE = 'classement', 'Signalement classé'

    # PROTECT : le journal ne doit jamais perdre l'auteur d'une action.
    acteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                               related_name='actions_auditees')
    action = models.CharField(max_length=20, choices=Action.choices)
    cible_type = models.CharField(max_length=50)
    cible_id = models.PositiveIntegerField()
    date_action = models.DateTimeField(auto_now_add=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-date_action']
        verbose_name = "entrée d'audit"
        verbose_name_plural = "journal d'audit"

    def __str__(self):
        return f'{self.get_action_display()} par {self.acteur}'
