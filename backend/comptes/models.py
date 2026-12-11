from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone


class Etablissement(models.Model):
    """Une école (MCD : ÉTABLISSEMENT)."""

    class Type(models.TextChoices):
        ECOLE = 'ecole', "École d'ingénieurs"
        UNIVERSITE = 'universite', 'Université'

    uai = models.CharField('code UAI', max_length=8, unique=True)
    nom = models.CharField(max_length=200)
    sigle = models.CharField(max_length=20)                 # « ENSISA »
    type = models.CharField(max_length=20, choices=Type.choices)
    site_web = models.URLField(blank=True)

    def __str__(self):
        return self.sigle


class DomaineMail(models.Model):
    """Domaine d'adresse accepté à l'inscription (MCD : DOMAINE_MAIL, POSSÉDER)."""

    etablissement = models.ForeignKey(Etablissement, on_delete=models.CASCADE,
                                      related_name='domaines')
    domaine = models.CharField(max_length=100, unique=True)   # « uha.fr »
    public_cible = models.CharField(max_length=100, blank=True)  # « étudiants »
    actif = models.BooleanField(default=True)

    def __str__(self):
        return self.domaine


class Campus(models.Model):
    """Site géographique d'un établissement (MCD : CAMPUS, SITUER)."""

    etablissement = models.ForeignKey(Etablissement, on_delete=models.CASCADE,
                                      related_name='campus')
    nom = models.CharField(max_length=100)
    adresse = models.CharField(max_length=200)
    ville = models.CharField(max_length=100)
    code_postal = models.CharField(max_length=10)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name_plural = 'campus'

    def __str__(self):
        return f'{self.etablissement} · {self.nom}'


class UtilisateurManager(BaseUserManager):
    """Crée des utilisateurs identifiés par leur e-mail (pas de « username »)."""

    use_in_migrations = True

    def create_user(self, email, password=None, **champs):
        """Crée un compte avec une adresse en minuscules."""
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        utilisateur = self.model(email=self.normalize_email(email).lower(), **champs)
        utilisateur.set_password(password)   # hache le mot de passe (jamais en clair)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_superuser(self, email, password=None, **champs):
        """Crée un administrateur actif (manage.py createsuperuser)."""
        champs.setdefault('is_staff', True)
        champs.setdefault('is_superuser', True)
        champs.setdefault('role_global', Utilisateur.Role.ADMIN)
        champs.setdefault('statut', Utilisateur.Statut.ACTIF)
        return self.create_user(email, password, **champs)


class Utilisateur(AbstractUser):
    """Compte d'Agora (MCD : UTILISATEUR).

    On hérite d'AbstractUser pour garder tout le système de Django (hachage
    des mots de passe, sessions, groupes, admin). L'identifiant de connexion
    est l'e-mail ; le champ ``username`` est supprimé. ``first_name`` et
    ``last_name`` jouent le rôle de prénom et nom, ``date_joined`` celui de
    date_inscription, ``password`` celui de mot_de_passe_hash.
    """

    class Role(models.TextChoices):
        ETUDIANT = 'etudiant', 'Étudiant'
        ADMIN = 'admin', 'Administrateur'

    class Statut(models.TextChoices):
        EN_ATTENTE = 'attente', 'En attente'
        ACTIF = 'actif', 'Actif'
        SUSPENDU = 'suspendu', 'Suspendu'

    class Genre(models.TextChoices):
        FEMME = 'femme', 'Femme'
        HOMME = 'homme', 'Homme'
        AUTRE = 'autre', 'Autre'
        NON_RENSEIGNE = 'non_renseigne', 'Je ne souhaite pas répondre'

    username = None
    email = models.EmailField('adresse universitaire', unique=True)
    email_verifie_le = models.DateTimeField(null=True, blank=True)
    pseudo = models.CharField(max_length=40, blank=True)
    genre = models.CharField(max_length=20, choices=Genre.choices, blank=True)
    role_global = models.CharField(max_length=10, choices=Role.choices, default=Role.ETUDIANT)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.EN_ATTENTE)
    suspendu_jusqu_au = models.DateTimeField(null=True, blank=True)
    derniere_activite = models.DateTimeField(null=True, blank=True)
    campus = models.ForeignKey(Campus, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name='etudiants')          # ÉTUDIER (0,1)
    espaces = models.ManyToManyField('forum.Espace', through='forum.Adhesion',
                                     related_name='membres', blank=True)  # ÊTRE_MEMBRE

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = UtilisateurManager()

    def save(self, *args, **kwargs):
        # Un compte en attente de validation ne peut pas se connecter :
        # le système d'authentification de Django refuse is_active=False.
        """Recalcule is_active à partir du statut avant d'enregistrer."""
        self.is_active = self.statut != self.Statut.EN_ATTENTE
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.email

    # --- Méthodes métier : les vues et templates posent des questions simples
    @property
    def initiales(self):
        """Initiales affichées dans les avatars."""
        return (self.first_name[:1] + self.last_name[:1]).upper() or self.email[:2].upper()

    @property
    def est_admin(self):
        """Rôle administrateur ou superutilisateur."""
        return self.role_global == self.Role.ADMIN or self.is_superuser

    @property
    def est_suspendu(self):
        """Suspendu sans date de fin, ou pas encore terminé."""
        if self.statut != self.Statut.SUSPENDU:
            return False
        return self.suspendu_jusqu_au is None or self.suspendu_jusqu_au > timezone.now()

    @property
    def est_moderateur(self):
        """Administrateur, ou modérateur d'au moins un espace."""
        from forum.models import Adhesion
        return self.est_admin or self.adhesions.filter(
            role_espace=Adhesion.Role.MODERATEUR).exists()

    def est_membre(self, espace):
        """Ce compte a-t-il une adhésion à cet espace ?"""
        return self.adhesions.filter(espace=espace).exists()

    def peut_moderer(self, espace):
        """Admin global, ou modérateur de cet espace."""
        from forum.models import Adhesion
        return self.est_admin or self.adhesions.filter(
            espace=espace, role_espace=Adhesion.Role.MODERATEUR).exists()


class Invitation(models.Model):
    """Invitation par e-mail à rejoindre un espace (MCD : INVITATION, INVITER, DONNER_ACCÈS)."""

    email_invite = models.EmailField()
    jeton_hash = models.CharField(max_length=64, unique=True)   # SHA-256 du jeton, jamais le jeton
    envoyee_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    utilisee_le = models.DateTimeField(null=True, blank=True)
    invite_par = models.ForeignKey(Utilisateur, on_delete=models.CASCADE,
                                   related_name='invitations_envoyees')
    espace = models.ForeignKey('forum.Espace', on_delete=models.CASCADE,
                               related_name='invitations')

    @property
    def est_valide(self):
        """Pas encore utilisée et pas périmée."""
        return self.utilisee_le is None and self.expire_le > timezone.now()
