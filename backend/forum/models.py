from django.conf import settings
from django.db import models
from django.db.models import Count, Exists, F, IntegerField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone


class EspaceQuerySet(models.QuerySet):
    """Filtres sur les espaces."""
    def accessibles_a(self, utilisateur):
        """Espaces où ce compte peut lire et publier.

        Les administrateurs voient tout. Les autres voient les espaces dont ils
        sont membres, plus les espaces ouverts à tout leur établissement.
        """
        if utilisateur.est_admin:
            return self.all()
        mes_espaces = utilisateur.espaces.all()
        return self.filter(
            Q(pk__in=mes_espaces.values("pk"))
            | Q(
                visibilite=Espace.Visibilite.ETABLISSEMENT,
                etablissement__in=mes_espaces.values("etablissement"),
            )
        )


class Espace(models.Model):
    """Un salon : promo, association, établissement ou annonces."""
    class Type(models.TextChoices):
        PROMO = "promo", "Promo"
        ASSO = "asso", "Association"
        ETABLISSEMENT = "etablissement", "Tout l'établissement"
        ANNONCES = "annonces", "Annonces"

    class Visibilite(models.TextChoices):
        PRIVE = "prive", "Privé, sur invitation"
        ETABLISSEMENT = "etablissement", "Visible par tout l'établissement"

    nom = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    type = models.CharField(max_length=20, choices=Type.choices)
    visibilite = models.CharField(
        max_length=20, choices=Visibilite.choices, default=Visibilite.PRIVE
    )
    anonymat_autorise = models.BooleanField(default=True)
    regles = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    etablissement = models.ForeignKey(
        "comptes.Etablissement",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="espaces",
    )

    objects = EspaceQuerySet.as_manager()

    def __str__(self):
        return self.nom

    def get_absolute_url(self):
<<<<<<< HEAD
        return reverse("forum:fil_espace", kwargs={"slug": self.slug})
=======
        """Adresse du fil de cet espace."""
        return reverse("forum:fil", kwargs={"slug": self.slug})
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906


class Adhesion(models.Model):
    """Lien entre un compte et un espace, avec son rôle."""
    class Role(models.TextChoices):
        MEMBRE = "membre", "Membre"
        MODERATEUR = "moderateur", "Modérateur"

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="adhesions"
    )
    espace = models.ForeignKey(
        Espace, on_delete=models.CASCADE, related_name="adhesions"
    )
    role_espace = models.CharField(
        max_length=12, choices=Role.choices, default=Role.MEMBRE
    )
    adhere_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["utilisateur", "espace"], name="adhesion_unique"
            )
        ]


class Cours(models.Model):
    """Matière d'un espace, avec la couleur de son étiquette."""
    class Couleur(models.TextChoices):
        JAUNE = "jaune"
        ROSE = "rose"
        VERT = "vert"
        BLEU = "bleu"

    espace = models.ForeignKey(Espace, on_delete=models.CASCADE, related_name="cours")
    intitule = models.CharField(max_length=100)
    code = models.CharField(max_length=20, blank=True)
    semestre = models.CharField(max_length=10, blank=True)
    couleur = models.CharField(
        max_length=10, choices=Couleur.choices, default=Couleur.JAUNE
    )

    class Meta:
        verbose_name_plural = "cours"

    def __str__(self):
        return self.intitule


class Publication(models.Model):
    """Partie commune aux sujets et aux réponses."""
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="publications"
    )
    contenu = models.TextField()
    anonyme = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)
    # Rempli seulement quand l'auteur change son texte (affiche « modifié »).
    edite_le = models.DateTimeField(null=True, blank=True)
    supprime_le = models.DateTimeField(null=True, blank=True)

    def nom_affiche_pour(self, lecteur):
        """Nom de l'auteur ; masqué si anonyme (sauf pour un administrateur)."""
        if self.anonyme and not lecteur.est_admin:
            return "Étudiant anonyme"
        return str(self.auteur)

    def initiales_pour(self, lecteur):
        """Initiales de l'avatar, « ? » si anonyme."""
        return "?" if self.anonyme and not lecteur.est_admin else self.auteur.initiales

    def retirer(self):
        """Cache la publication sans la détruire (auteur ou modération)."""
        self.supprime_le = timezone.now()
        self.save(update_fields=["supprime_le"])
        # Une meilleure réponse retirée : le sujet n'est plus résolu.
        sujet = self.sujet_parent
        if sujet.meilleure_reponse_id == self.pk:
            sujet.annuler_validation()

    @property
    def concrete(self):
        """Retrouve le Sujet ou la Reponse derrière une Publication."""
        if type(self) is not Publication:
            return self
        return getattr(self, "comme_sujet", None) or self.comme_reponse

    @property
    def sujet_parent(self):
        """Le sujet lui-même, ou celui auquel la réponse appartient."""
        objet = self.concrete
        return objet if isinstance(objet, Sujet) else objet.sujet

    @property
    def espace_parent(self):
        """Espace du sujet auquel la publication appartient."""
        return self.sujet_parent.espace


class PublicationQuerySet(models.QuerySet):
    """Filtres communs aux sujets et aux réponses."""
    def visibles(self):
        """Sans les publications supprimées."""
        return self.filter(supprime_le__isnull=True)

    def avec_score(self):
        """Ajoute le total des votes (score)."""
        total = (
            Vote.objects.filter(publication=OuterRef("pk"))
            .values("publication")
            .annotate(total=Sum("valeur"))
            .values("total")
        )
        return self.annotate(
            score=Coalesce(Subquery(total, output_field=IntegerField()), 0)
        )

    def avec_mon_vote(self, utilisateur):
        """Ajoute « a_vote » : ce compte a-t-il voté pour la publication ?"""
        return self.annotate(
            a_vote=Exists(
                Vote.objects.filter(publication=OuterRef("pk"), utilisateur=utilisateur)
            )
        )


class SujetQuerySet(PublicationQuerySet):
    """Filtres propres aux sujets."""
    def avec_compteurs(self):
        """Score et nombre de réponses visibles."""
        return self.avec_score().annotate(
            nb_reponses=Count(
                "reponses", filter=Q(reponses__supprime_le__isnull=True), distinct=True
            )
        )


class Sujet(Publication):
    """Une question et ses réponses."""
    class Statut(models.TextChoices):
        OUVERT = "ouvert", "Ouvert"
        RESOLU = "resolu", "Résolu"

    publication_ptr = models.OneToOneField(
        Publication,
        on_delete=models.CASCADE,
        parent_link=True,
        primary_key=True,
        related_name="comme_sujet",
    )
    espace = models.ForeignKey(Espace, on_delete=models.CASCADE, related_name="sujets")
    cours = models.ForeignKey(
        Cours, null=True, blank=True, on_delete=models.SET_NULL, related_name="sujets"
    )
    titre = models.CharField(max_length=150)
    epingle = models.BooleanField(default=False)
    verrouille = models.BooleanField(default=False)
    statut = models.CharField(
        max_length=10, choices=Statut.choices, default=Statut.OUVERT
    )
    meilleure_reponse = models.OneToOneField(
        "Reponse",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="validee_pour",
    )
    nb_vues = models.PositiveIntegerField(default=0)
    # « Suivre » : être prévenu des réponses sans avoir écrit.
    suiveurs = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="sujets_suivis"
    )

    objects = SujetQuerySet.as_manager()

    class Meta:
        ordering = ["-epingle", "-cree_le"]

    def __str__(self):
        return self.titre

    def get_absolute_url(self):
        """Adresse de la page du sujet."""
        return reverse("forum:sujet", kwargs={"pk": self.pk})

    def valider(self, reponse):
        """Choisit la meilleure réponse : le sujet est résolu."""
        self.meilleure_reponse = reponse
        self.statut = self.Statut.RESOLU
        self.save(update_fields=["meilleure_reponse", "statut"])

    def annuler_validation(self):
        """Plus de meilleure réponse : le sujet redevient ouvert."""
        self.meilleure_reponse = None
        self.statut = self.Statut.OUVERT
        self.save(update_fields=["meilleure_reponse", "statut"])

    def basculer_suivi(self, utilisateur):
        """Suit le sujet, ou arrête. Renvoie True si le compte le suit."""
        if self.suiveurs.filter(pk=utilisateur.pk).exists():
            self.suiveurs.remove(utilisateur)
            return False
        self.suiveurs.add(utilisateur)
        return True

    def compter_une_vue(self):
        """Ajoute 1 au compteur (calcul fait par la base : rien ne se perd)."""
        Sujet.objects.filter(pk=self.pk).update(nb_vues=F("nb_vues") + 1)
        self.nb_vues += 1


class Reponse(Publication):
    """Réponse à un sujet."""
    publication_ptr = models.OneToOneField(
        Publication,
        on_delete=models.CASCADE,
        parent_link=True,
        primary_key=True,
        related_name="comme_reponse",
    )
    sujet = models.ForeignKey(Sujet, on_delete=models.CASCADE, related_name="reponses")

    objects = PublicationQuerySet.as_manager()

    class Meta:
        ordering = ["cree_le"]


class Vote(models.Model):
    """Le vote d'un compte pour une publication."""
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="votes"
    )
    publication = models.ForeignKey(
        Publication, on_delete=models.CASCADE, related_name="votes"
    )
    valeur = models.SmallIntegerField(default=1)
    vote_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["utilisateur", "publication"], name="un_vote_par_personne"
            )
        ]

    @classmethod
    def basculer(cls, utilisateur, publication):
        """Pose le vote, ou le retire s'il existait. Renvoie True s'il est posé."""
        vote, cree = cls.objects.get_or_create(
            utilisateur=utilisateur, publication=publication
        )
        if not cree:
            vote.delete()
        return cree


class PieceJointe(models.Model):
    """Fichier joint à une publication (pas encore proposé sur le site)."""
    publication = models.ForeignKey(
        Publication, on_delete=models.CASCADE, related_name="pieces_jointes"
    )
    fichier = models.FileField(upload_to="pieces/%Y/%m/")
    nom_fichier = models.CharField(max_length=200)
    type_mime = models.CharField(max_length=100)
    taille_octets = models.PositiveIntegerField()


class NotificationQuerySet(models.QuerySet):
    """Filtres sur les notifications."""
    def visibles_par(self, utilisateur):
        """Avertissements, et réponses que ce compte peut encore lire."""
        return self.filter(destinataire=utilisateur).filter(
            Q(publication_avertie__isnull=False)
            | Q(
                reponse__supprime_le__isnull=True,
                reponse__sujet__supprime_le__isnull=True,
                reponse__sujet__espace__in=Espace.objects.accessibles_a(utilisateur),
            )
        )

    def non_lues(self):
        """Celles qui n'ont pas encore été ouvertes."""
        return self.filter(lue_le__isnull=True)

    def marquer_lues(self):
        """Date la lecture des notifications non lues."""
        return self.non_lues().update(lue_le=timezone.now())


class Notification(models.Model):
    """Une ligne par personne à prévenir.

    Soit « quelqu'un a répondu » (``reponse``), soit un avertissement de la
    modération (``publication_avertie``).
    """

    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    reponse = models.ForeignKey(
        Reponse,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    publication_avertie = models.ForeignKey(
        Publication,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="avertissements",
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    lue_le = models.DateTimeField(null=True, blank=True)

    objects = NotificationQuerySet.as_manager()

    class Meta:
        ordering = ["-cree_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["destinataire", "reponse"], name="une_notification_par_reponse"
            )
        ]

    @classmethod
    def prevenir(cls, reponse):
        """Prévient l'auteur du sujet, ceux qui y ont répondu et ceux qui le suivent.

        La personne qui vient d'écrire n'est pas prévenue de sa propre réponse.
        """
        sujet = reponse.sujet
        a_prevenir = set(sujet.reponses.visibles().values_list("auteur_id", flat=True))
        a_prevenir.add(sujet.auteur_id)
        a_prevenir.update(sujet.suiveurs.values_list("pk", flat=True))
        a_prevenir.discard(reponse.auteur_id)
        cls.objects.bulk_create(
            [cls(destinataire_id=pk, reponse=reponse) for pk in a_prevenir]
        )

    @property
    def sujet(self):
        """Sujet concerné par la notification."""
        return (self.reponse or self.publication_avertie).sujet_parent

    @property
    def adresse(self):
        """Lien vers le contenu, ou "" s'il a été retiré."""
        publication = self.reponse or self.publication_avertie.concrete
        if publication.supprime_le or self.sujet.supprime_le:
            return ""
        ancre = "" if isinstance(publication, Sujet) else f"#reponse-{publication.pk}"
        return self.sujet.get_absolute_url() + ancre
