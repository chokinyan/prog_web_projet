# 2 · Du MCD aux modèles Django

[← 1 · Installation](01-installation-et-structure.md) · [Sommaire](README.md) · Suivant : [3 · Comptes et droits →](03-comptes-et-droits.md)

> **État au 10/12** · **fait** : modèles, migrations, admin et commande `donnees_demo` (champ `genre` ajouté en plus). Guide utile pour l'oral.
> Détail : [AVANCEMENT.md](../AVANCEMENT.md).

La maquette Figma contient une page **« Cahier · MCD »** (notation Merise).
Ce guide la traduit en modèles Django. Vous pourrez montrer au jury que la base
de données découle d'une vraie conception.

## 2.1 Les règles de traduction Merise → Django

| Dans le MCD | En Django | Exemple |
|---|---|---|
| Entité | une classe `models.Model` | `ESPACE` → `class Espace` |
| Identifiant souligné (`id_espace`) | rien à écrire : Django crée `id` automatiquement | |
| Association **1,1 — 0,n** (ou 1,n) | `ForeignKey` **du côté 1,1** | `CONTENIR` : un sujet est dans 1 espace → `Sujet.espace = ForeignKey(Espace)` |
| Association **0,1 — 0,n** | `ForeignKey(…, null=True, blank=True)` | `CONCERNER` : un sujet concerne 0 ou 1 cours |
| Association **0,1 — 0,1** | `OneToOneField(…, null=True)` | `VALIDER` : la meilleure réponse d'un sujet |
| Association **n,n sans attribut** | `ManyToManyField` | |
| Association **n,n porteuse** (ovale jaune) | modèle intermédiaire + `ManyToManyField(through=…)`, ou simple modèle avec deux `ForeignKey` | `ÊTRE_MEMBRE (role_espace, adhere_le)` → `Adhesion` ; `VOTER (valeur, vote_le)` → `Vote` |
| Héritage **XT** (exclusif et total) | héritage multi-tables : `class Sujet(Publication)` | `PUBLICATION` → `SUJET` / `RÉPONSE` |

> **Pourquoi l'héritage pour `PUBLICATION` ?** Un sujet et une réponse ont
> tous deux un auteur, un contenu, l'anonymat, des votes, des signalements et
> des pièces jointes. En mettant ces attributs dans `Publication`, **un seul**
> modèle `Vote` et **un seul** modèle `Signalement` suffisent : ils pointent
> vers `Publication`, que ce soit un sujet ou une réponse. Avec l'héritage
> multi-tables, Django crée une table `forum_publication` et une table par
> enfant, liées par une clé `publication_ptr`.

## 2.2 Choix de conception à connaître

- **Le nom réel de l'auteur est toujours stocké** (`ÉCRIRE` est 1,1), même
  pour une publication anonyme. L'anonymat ne joue **qu'à l'affichage**.
  C'est ce qui permet « anonyme pour la promo, pas pour la modération ».
- **Suppression douce** : une publication retirée par un modérateur reçoit une
  date `supprime_le` au lieu d'être effacée. Le signalement garde ainsi une
  trace de ce qui a été retiré.
- Les **énumérations** (rôle, statut, motif…) utilisent `models.TextChoices`.
  Le code se lit mieux (`Statut.ACTIF` plutôt que `'actif'`) et l'admin Django
  affiche des listes déroulantes.
- Les **compteurs** (score, nombre de réponses) ne sont **pas stockés** : ils
  sont calculés par la base avec `annotate()`. Ils ne peuvent donc pas devenir
  faux. Seul `nb_vues` est stocké, car rien ne permet de le recalculer.

## 2.3 App `comptes`

```python
# comptes/models.py
"""Utilisateurs, établissements et moyens d'authentification."""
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
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        utilisateur = self.model(email=self.normalize_email(email).lower(), **champs)
        utilisateur.set_password(password)   # hache le mot de passe (jamais en clair)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_superuser(self, email, password=None, **champs):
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
        self.is_active = self.statut != self.Statut.EN_ATTENTE
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.email

    # --- Méthodes métier : les vues et templates posent des questions simples
    @property
    def initiales(self):
        return (self.first_name[:1] + self.last_name[:1]).upper() or self.email[:2].upper()

    @property
    def est_admin(self):
        return self.role_global == self.Role.ADMIN or self.is_superuser

    @property
    def est_suspendu(self):
        if self.statut != self.Statut.SUSPENDU:
            return False
        return self.suspendu_jusqu_au is None or self.suspendu_jusqu_au > timezone.now()

    def est_membre(self, espace):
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
        return self.utilisee_le is None and self.expire_le > timezone.now()
```

`IDENTITÉ_EXTERNE` (connexion CAS/Microsoft) et `CLÉ_D'ACCÈS` (WebAuthn) ne
servent qu'aux méthodes de connexion qu'on n'implémente pas. Vous pouvez les
déclarer pour être fidèles au MCD, mais elles resteront vides. Indiquez-le
dans le rapport :

```python
class IdentiteExterne(models.Model):
    """Compte lié chez un fournisseur (CAS, Microsoft) — S'AUTHENTIFIER."""
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name='identites')
    fournisseur = models.CharField(max_length=30)
    identifiant_externe = models.CharField(max_length=200)
    email_fournisseur = models.EmailField(blank=True)
    liee_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['fournisseur', 'identifiant_externe'],
                                               name='identite_unique')]
```

## 2.4 App `forum`

```python
# forum/models.py
"""Espaces (salons), cours, sujets, réponses, votes et pièces jointes."""
from django.conf import settings
from django.db import models
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone


class Espace(models.Model):
    """Un salon de discussion : une promo, une asso… (MCD : ESPACE)."""

    class Type(models.TextChoices):
        PROMO = 'promo', 'Promo'
        ASSO = 'asso', 'Association'
        ETABLISSEMENT = 'etablissement', 'Tout l\'établissement'
        ANNONCES = 'annonces', 'Annonces'

    class Visibilite(models.TextChoices):
        PRIVE = 'prive', 'Privé, sur invitation'
        ETABLISSEMENT = 'etablissement', "Visible par tout l'établissement"

    nom = models.CharField(max_length=100)                 # « ENSISA · 1A IR »
    slug = models.SlugField(unique=True)                    # « ensisa-1a-ir » → dans l'URL
    type = models.CharField(max_length=20, choices=Type.choices)
    visibilite = models.CharField(max_length=20, choices=Visibilite.choices,
                                  default=Visibilite.PRIVE)
    anonymat_autorise = models.BooleanField(default=True)
    regles = models.TextField(blank=True)                    # post-it « Règles de la classe »
    cree_le = models.DateTimeField(auto_now_add=True)
    etablissement = models.ForeignKey('comptes.Etablissement', null=True, blank=True,
                                      on_delete=models.SET_NULL,
                                      related_name='espaces')   # RATTACHER (0,1)

    def __str__(self):
        return self.nom

    def get_absolute_url(self):
        return reverse('forum:fil', kwargs={'slug': self.slug})


class Adhesion(models.Model):
    """Association porteuse ÊTRE_MEMBRE (role_espace, adhere_le)."""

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
    """Une matière proposée dans un espace (MCD : COURS, PROPOSER)."""

    class Couleur(models.TextChoices):           # couleur du surligneur dans l'interface
        JAUNE = 'jaune'
        ROSE = 'rose'
        VERT = 'vert'
        BLEU = 'bleu'

    espace = models.ForeignKey(Espace, on_delete=models.CASCADE, related_name='cours')
    intitule = models.CharField(max_length=100)        # « Algo & structures »
    code = models.CharField(max_length=20, blank=True)
    semestre = models.CharField(max_length=10, blank=True)   # « S5 »
    couleur = models.CharField(max_length=10, choices=Couleur.choices, default=Couleur.JAUNE)

    class Meta:
        verbose_name_plural = 'cours'

    def __str__(self):
        return self.intitule


class Publication(models.Model):
    """Ce qu'ont en commun un sujet et une réponse (MCD : PUBLICATION, ÉCRIRE).

    Héritage XT : chaque publication est soit un ``Sujet``, soit une ``Reponse``.
    """

    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name='publications')
    contenu = models.TextField()
    anonyme = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)
    supprime_le = models.DateTimeField(null=True, blank=True)     # suppression douce

    def nom_affiche_pour(self, lecteur):
        """Nom à afficher selon QUI regarde : c'est ici que vit l'anonymat."""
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
        """Renvoie l'objet Sujet ou Reponse correspondant à cette publication."""
        if type(self) is not Publication:          # déjà un Sujet ou une Reponse
            return self
        return getattr(self, 'comme_sujet', None) or self.comme_reponse

    @property
    def espace_parent(self):
        """Espace où se trouve la publication (utile pour vérifier les droits)."""
        objet = self.concrete
        return objet.espace if isinstance(objet, Sujet) else objet.sujet.espace


class PublicationQuerySet(models.QuerySet):
    """Requêtes réutilisables : ``Sujet.objects.visibles().avec_compteurs()``."""

    def visibles(self):
        return self.filter(supprime_le__isnull=True)

    def avec_score(self):
        # Sous-requête plutôt que Sum('votes__valeur') : voir l'encadré ci-dessous.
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
    """Un fil de discussion dans un espace (MCD : SUJET, CONTENIR, CONCERNER, VALIDER)."""

    class Statut(models.TextChoices):
        OUVERT = 'ouvert', 'Ouvert'
        RESOLU = 'resolu', 'Résolu'

    # Lien vers la table parente, nommé explicitement (voir l'encadré « conflit de noms »)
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
        ordering = ['-epingle', '-cree_le']      # épinglés d'abord, puis les plus récents

    def __str__(self):
        return self.titre

    def get_absolute_url(self):
        return reverse('forum:sujet', kwargs={'pk': self.pk})

    def valider(self, reponse):
        """L'auteur coche la meilleure réponse : le sujet passe « Résolu »."""
        self.meilleure_reponse = reponse
        self.statut = self.Statut.RESOLU
        self.save(update_fields=['meilleure_reponse', 'statut'])


class Reponse(Publication):
    """Un message dans un sujet (MCD : RÉPONSE, RÉPONDRE)."""

    publication_ptr = models.OneToOneField(Publication, on_delete=models.CASCADE,
                                           parent_link=True, primary_key=True,
                                           related_name='comme_reponse')
    sujet = models.ForeignKey(Sujet, on_delete=models.CASCADE, related_name='reponses')

    objects = PublicationQuerySet.as_manager()

    class Meta:
        ordering = ['cree_le']


class Vote(models.Model):
    """Association porteuse VOTER (valeur, vote_le)."""

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name='votes')
    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name='votes')
    valeur = models.SmallIntegerField(default=1)      # +1 ; -1 si vous ajoutez le vote négatif
    vote_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['utilisateur', 'publication'],
                                               name='un_vote_par_personne')]


class PieceJointe(models.Model):
    """Fichier joint à une publication (MCD : PIÈCE_JOINTE, JOINDRE)."""

    publication = models.ForeignKey(Publication, on_delete=models.CASCADE,
                                    related_name='pieces_jointes')
    fichier = models.FileField(upload_to='pieces/%Y/%m/')   # chemin_stockage = fichier.name
    nom_fichier = models.CharField(max_length=200)
    type_mime = models.CharField(max_length=100)
    taille_octets = models.PositiveIntegerField()
```

> **Conflit de noms dans l'héritage.** Par défaut, Django relie
> `Publication` à son enfant `Sujet` par un accès nommé… `publication.sujet`.
> Or `Reponse` (qui hérite aussi de `Publication`) a déjà un champ `sujet` :
> le sujet auquel elle répond. `manage.py check` refuse ce doublon
> (erreur `models.E006`). On nomme donc le lien parent nous-mêmes :
> `publication_ptr = OneToOneField(Publication, parent_link=True,
> related_name='comme_sujet')`. On écrit ainsi `publication.comme_sujet` /
> `publication.comme_reponse`, et `reponse.sujet` reste « le sujet de la
> réponse ».

> **Piège classique des `annotate()` multiples** : écrire
> `annotate(score=Sum('votes__valeur'), nb=Count('reponses'))` fait **une
> jointure avec les votes ET une avec les réponses**. Chaque vote est alors
> compté une fois par réponse : un sujet à 3 votes et 4 réponses aurait un
> score de 12. `Count(…, distinct=True)` corrige le compte, mais pas la
> somme. D'où la **sous-requête** (`Subquery`) pour le score.

> **`FileField` et non `ImageField`** : `ImageField` exige la bibliothèque
> Pillow, interdite ici. Pour une photo de profil, utilisez aussi un
> `FileField`, en vérifiant l'extension (`FileExtensionValidator(['jpg',
> 'png', 'webp'])`) et la taille dans le formulaire.

## 2.5 App `moderation`

```python
# moderation/models.py
"""Signalements et journal d'audit."""
from django.conf import settings
from django.db import models


class Signalement(models.Model):
    """Un utilisateur signale une publication (MCD : SIGNALEMENT, SIGNALER, ÉMETTRE, TRAITER)."""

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


class EntreeAudit(models.Model):
    """Trace d'une action sensible (MCD : ENTRÉE_AUDIT, AGIR)."""

    class Action(models.TextChoices):
        IDENTITE_CONSULTEE = 'identite', "Consultation de l'identité d'un anonyme"
        PUBLICATION_RETIREE = 'retrait', 'Publication retirée'
        AVERTISSEMENT = 'avertissement', 'Avertissement'
        SUSPENSION = 'suspension', 'Suspension'
        INSCRIPTION_VALIDEE = 'validation', 'Inscription validée'
        SIGNALEMENT_CLASSE = 'classement', 'Signalement classé'

    acteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                               related_name='actions_auditees')
    action = models.CharField(max_length=20, choices=Action.choices)
    cible_type = models.CharField(max_length=50)          # « publication », « utilisateur »…
    cible_id = models.PositiveIntegerField()
    date_action = models.DateTimeField(auto_now_add=True)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-date_action']
        verbose_name = "entrée d'audit"
```

`on_delete=models.PROTECT` sur l'acteur : on ne peut pas supprimer un compte
qui a des actions dans le journal. Le journal ne peut pas « perdre » son
auteur.

## 2.6 Migrations et admin Django

```bash
python manage.py makemigrations comptes forum moderation
python manage.py migrate
python manage.py createsuperuser          # demande l'e-mail (et plus le username)
```

> Comme `comptes.Utilisateur` pointe vers `forum.Espace` (et inversement),
> lancez `makemigrations` **avec les trois apps en même temps**. Django
> résout alors seul les dépendances croisées.

Enregistrez les modèles dans l'admin Django pour pouvoir tout inspecter :

```python
# forum/admin.py
from django.contrib import admin
from .models import Adhesion, Cours, Espace, Reponse, Sujet


class AdhesionInline(admin.TabularInline):
    model = Adhesion
    extra = 0


@admin.register(Espace)
class EspaceAdmin(admin.ModelAdmin):
    list_display = ['nom', 'type', 'visibilite']
    prepopulated_fields = {'slug': ['nom']}
    inlines = [AdhesionInline]


@admin.register(Sujet)
class SujetAdmin(admin.ModelAdmin):
    list_display = ['titre', 'espace', 'auteur', 'anonyme', 'statut', 'epingle', 'cree_le']
    list_filter = ['espace', 'statut', 'epingle']
    search_fields = ['titre', 'contenu']


admin.site.register([Cours, Reponse])
```

Pour `Utilisateur`, héritez de `django.contrib.auth.admin.UserAdmin` et
adaptez `ordering = ['email']`, `list_display` et `fieldsets` (qui citent
`username` par défaut).

## 2.7 Des données de démonstration en une commande

Pour la soutenance, et pour que les trois membres aient la même base,
créez une **commande de gestion** qui recrée les données de la maquette
(ENSISA · 1A IR, Lucas M., le sujet sur la complexité…) :

```python
# forum/management/commands/donnees_demo.py
"""python manage.py donnees_demo : remplit la base avec les données de la maquette."""
from django.core.management.base import BaseCommand
from django.db import transaction

from comptes.models import DomaineMail, Etablissement, Utilisateur
from forum.models import Adhesion, Cours, Espace, Reponse, Sujet


class Command(BaseCommand):
    help = 'Crée un établissement, des espaces, des utilisateurs et des sujets de démonstration.'

    @transaction.atomic
    def handle(self, *args, **options):
        ensisa, _ = Etablissement.objects.get_or_create(
            uai='0681166Y', defaults={'nom': 'ENSISA', 'sigle': 'ENSISA', 'type': 'ecole'})
        DomaineMail.objects.get_or_create(domaine='uha.fr', defaults={'etablissement': ensisa})

        promo, _ = Espace.objects.get_or_create(
            slug='ensisa-1a-ir',
            defaults={'nom': 'ENSISA · 1A IR', 'type': Espace.Type.PROMO, 'etablissement': ensisa})
        algo, _ = Cours.objects.get_or_create(espace=promo, intitule='Algo & structures',
                                              defaults={'couleur': 'jaune'})

        lucas = self._utilisateur('lucas.martin@uha.fr', 'Lucas', 'Martin', promo)
        sarah = self._utilisateur('sarah.bernard@uha.fr', 'Sarah', 'Bernard', promo,
                                  role=Adhesion.Role.MODERATEUR)

        sujet, cree = Sujet.objects.get_or_create(
            espace=promo, titre="Complexité d'un parcours d'arbre : pourquoi O(n) et pas O(n log n) ?",
            defaults={'auteur': lucas, 'cours': algo,
                      'contenu': "Je bloque sur l'exercice 3 du TD…"})
        if cree:
            bonne = Reponse.objects.create(sujet=sujet, auteur=sarah,
                                           contenu="Ton erreur vient du comptage…")
            sujet.valider(bonne)
        self.stdout.write(self.style.SUCCESS('Données de démonstration prêtes.'))

    def _utilisateur(self, email, prenom, nom, espace, role=Adhesion.Role.MEMBRE):
        utilisateur, cree = Utilisateur.objects.get_or_create(
            email=email, defaults={'first_name': prenom, 'last_name': nom,
                                   'statut': Utilisateur.Statut.ACTIF})
        if cree:
            utilisateur.set_password('demo-agora-2026')   # mot de passe de démo, à changer
            utilisateur.save()
        Adhesion.objects.get_or_create(utilisateur=utilisateur, espace=espace,
                                       defaults={'role_espace': role})
        return utilisateur
```

## 2.8 Requêtes types (à connaître pour l'oral)

```python
# Les sujets d'un espace, avec score et nombre de réponses, en UNE requête
sujets = (Sujet.objects.visibles()
          .filter(espace=espace)
          .select_related('auteur', 'cours')      # évite une requête par sujet pour l'auteur
          .avec_compteurs())

# Onglet « Populaires »
sujets.order_by('-score')

# Onglet « Sans réponse »
sujets.filter(nb_reponses=0)

# Recherche (barre du haut) : titre OU contenu, insensible à la casse
from django.db.models import Q
Sujet.objects.filter(Q(titre__icontains=q) | Q(contenu__icontains=q))

# A-t-il déjà voté ?
Vote.objects.filter(utilisateur=user, publication=sujet).exists()
```

`select_related` et `annotate` évitent le **problème N+1** : sans eux, afficher
20 sujets lancerait 1 requête pour la liste, puis 20 pour les auteurs, puis
20 pour les votes…

[← 1 · Installation](01-installation-et-structure.md) · [Sommaire](README.md) · Suivant : [3 · Comptes et droits →](03-comptes-et-droits.md)
