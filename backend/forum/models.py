from django.conf import settings
from django.db import models
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone


class Espace(models.Model):
    class Type(models.TextChoices):
        PROMO = 'promo', 'Promo'
        ASSO = 'asso', 'Association'
        ETABLISSEMENT = 'etablissement', 'Tout l\'établissement'
        ANNONCES = 'annonces', 'Annonces'

    class Visibilite(models.TextChoices):
        PRIVE = 'prive', 'Privé, sur invitation'
        ETABLISSEMENT = 'etablissement', "Visible par tout l'établissement"

    nom = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    type = models.CharField(max_length=20, choices=Type.choices)
    visibilite = models.CharField(max_length=20, choices=Visibilite.choices,
                                  default=Visibilite.PRIVE)
    anonymat_autorise = models.BooleanField(default=True)
    regles = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    etablissement = models.ForeignKey('comptes.Etablissement', null=True, blank=True,
                                      on_delete=models.SET_NULL, related_name='espaces')

    def __str__(self):
        return self.nom

    def get_absolute_url(self):
        return reverse('forum:fil', kwargs={'slug': self.slug})


class Adhesion(models.Model):
    class Role(models.TextChoices):
        MEMBRE = 'membre', 'Membre'
        MODERATEUR = 'moderateur', 'Modérateur'

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name='adhesions')
    espace = models.ForeignKey(Espace, on_delete=models.CASCADE, related_name='adhesions')
    role_espace = models.CharField(max_length=12, choices=Role.choices, default=Role.MEMBRE)
    adhere_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['utilisateur', 'espace'],
                                               name='adhesion_unique')]


class Cours(models.Model):
    class Couleur(models.TextChoices):
        JAUNE = 'jaune'
        ROSE = 'rose'
        VERT = 'vert'
        BLEU = 'bleu'

    espace = models.ForeignKey(Espace, on_delete=models.CASCADE, related_name='cours')
    intitule = models.CharField(max_length=100)
    code = models.CharField(max_length=20, blank=True)
    semestre = models.CharField(max_length=10, blank=True)
    couleur = models.CharField(max_length=10, choices=Couleur.choices, default=Couleur.JAUNE)

    class Meta:
        verbose_name_plural = 'cours'

    def __str__(self):
        return self.intitule


class Publication(models.Model):
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name='publications')
    contenu = models.TextField()
    anonyme = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)
    supprime_le = models.DateTimeField(null=True, blank=True)

    def nom_affiche_pour(self, lecteur):
        if self.anonyme and not lecteur.est_admin:
            return 'Étudiant anonyme'
        return str(self.auteur)

    def initiales_pour(self, lecteur):
        return '?' if self.anonyme and not lecteur.est_admin else self.auteur.initiales

    def retirer(self):
        self.supprime_le = timezone.now()
        self.save(update_fields=['supprime_le'])

    @property
    def concrete(self):
        if type(self) is not Publication:
            return self
        return getattr(self, 'comme_sujet', None) or self.comme_reponse

    @property
    def espace_parent(self):
        objet = self.concrete
        return objet.espace if isinstance(objet, Sujet) else objet.sujet.espace


class PublicationQuerySet(models.QuerySet):
    def visibles(self):
        return self.filter(supprime_le__isnull=True)

    def avec_score(self):
        total = (Vote.objects.filter(publication=OuterRef('pk'))
                 .values('publication')
                 .annotate(total=Sum('valeur'))
                 .values('total'))
        return self.annotate(score=Coalesce(Subquery(total, output_field=IntegerField()), 0))


class SujetQuerySet(PublicationQuerySet):
    def avec_compteurs(self):
        return self.avec_score().annotate(
            nb_reponses=Count('reponses', filter=Q(reponses__supprime_le__isnull=True),
                              distinct=True))


class Sujet(Publication):
    class Statut(models.TextChoices):
        OUVERT = 'ouvert', 'Ouvert'
        RESOLU = 'resolu', 'Résolu'

    publication_ptr = models.OneToOneField(Publication, on_delete=models.CASCADE,
                                           parent_link=True, primary_key=True,
                                           related_name='comme_sujet')
    espace = models.ForeignKey(Espace, on_delete=models.CASCADE, related_name='sujets')
    cours = models.ForeignKey(Cours, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name='sujets')
    titre = models.CharField(max_length=150)
    epingle = models.BooleanField(default=False)
    verrouille = models.BooleanField(default=False)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.OUVERT)
    meilleure_reponse = models.OneToOneField('Reponse', null=True, blank=True,
                                             on_delete=models.SET_NULL,
                                             related_name='validee_pour')
    nb_vues = models.PositiveIntegerField(default=0)

    objects = SujetQuerySet.as_manager()

    class Meta:
        ordering = ['-epingle', '-cree_le']

    def __str__(self):
        return self.titre

    def get_absolute_url(self):
        return reverse('forum:sujet', kwargs={'pk': self.pk})

    def valider(self, reponse):
        self.meilleure_reponse = reponse
        self.statut = self.Statut.RESOLU
        self.save(update_fields=['meilleure_reponse', 'statut'])


class Reponse(Publication):
    publication_ptr = models.OneToOneField(Publication, on_delete=models.CASCADE,
                                           parent_link=True, primary_key=True,
                                           related_name='comme_reponse')
    sujet = models.ForeignKey(Sujet, on_delete=models.CASCADE, related_name='reponses')

    objects = PublicationQuerySet.as_manager()

    class Meta:
        ordering = ['cree_le']


class Vote(models.Model):
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name='votes')
    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name='votes')
    valeur = models.SmallIntegerField(default=1)
    vote_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['utilisateur', 'publication'],
                                               name='un_vote_par_personne')]


class PieceJointe(models.Model):
    publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                    related_name='pieces_jointes')
    fichier = models.FileField(upload_to='pieces/%Y/%m/')
    nom_fichier = models.CharField(max_length=200)
    type_mime = models.CharField(max_length=100)
    taille_octets = models.PositiveIntegerField()
