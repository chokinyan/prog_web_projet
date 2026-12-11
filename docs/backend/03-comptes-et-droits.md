# 3 · Comptes : inscription, connexion, droits

[← 2 · Modèles](02-modeles.md) · [Sommaire](README.md) · Suivant : [4 · Forum et API →](04-forum-et-api.md)

> **État au 10/12** · **fait** : inscription, connexion, déconnexion, protection des pages. **Reste** : validation depuis le site, suspension, invitations.
> Détail : [AVANCEMENT.md](../AVANCEMENT.md).

Pages concernées : `index.html`, `connexion.html`,
`connexion-mot-de-passe.html`, `inscription.html`.

## 3.1 Le parcours d'un compte

```text
inscription.html ──POST──► compte créé, statut « En attente » (is_active = False)
                                     │  + Adhesion à l'espace demandé
                                     ▼
          admin : tableau de bord « Inscriptions à valider » ──► « Valider » ──► statut « Actif »
                                                                                   │ e-mail envoyé
                                                                                   ▼
                                connexion-mot-de-passe.html ──POST──► session ouverte ──► fil
```

Un second chemin passe par une **invitation** : un admin invite une adresse,
la personne clique sur le lien reçu, crée son mot de passe et son compte est
**directement actif** (§3.6).

## 3.2 Inscription

### Le formulaire

Toute la validation est dans le **formulaire** : la vue reste courte, et les
règles sont au même endroit.

```python
# comptes/forms.py
"""Formulaires d'inscription et de connexion."""
from django import forms
from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm

from forum.models import Adhesion, Espace
from .models import DomaineMail, Utilisateur


class InscriptionForm(forms.ModelForm):
    """Demande d'accès : crée un compte en attente de validation."""

    espace = forms.ModelChoiceField(
        queryset=Espace.objects.filter(type=Espace.Type.PROMO),
        label='Espace demandé', empty_label=None)
    password1 = forms.CharField(label='Mot de passe', widget=forms.PasswordInput,
                                help_text='8 caractères minimum')
    password2 = forms.CharField(label='Confirme le mot de passe', widget=forms.PasswordInput)
    charte = forms.BooleanField(label="J'accepte les règles de la classe")

    class Meta:
        model = Utilisateur
        fields = ['first_name', 'last_name', 'email']

    def clean_email(self):
        """Refuse les adresses hors des domaines universitaires autorisés."""
        email = self.cleaned_data['email'].lower()
        domaine = email.rsplit('@', 1)[-1]
        autorises = set(DomaineMail.objects.filter(actif=True).values_list('domaine', flat=True))
        if not autorises:
            autorises = set(settings.AGORA_DOMAINES_PAR_DEFAUT)
        if domaine not in autorises:
            raise forms.ValidationError(
                'Utilise ton adresse universitaire (%(domaines)s).',
                params={'domaines': ', '.join('@' + d for d in sorted(autorises))})
        return email

    def clean(self):
        donnees = super().clean()
        mdp1, mdp2 = donnees.get('password1'), donnees.get('password2')
        if mdp1 and mdp2 and mdp1 != mdp2:
            self.add_error('password2', 'Les deux mots de passe ne sont pas identiques.')
        if mdp1:
            # Les validateurs de AUTH_PASSWORD_VALIDATORS (longueur, mot trop courant…)
            try:
                password_validation.validate_password(mdp1, self.instance)
            except forms.ValidationError as erreur:
                self.add_error('password1', erreur)
        return donnees

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data['password1'])
        utilisateur.statut = Utilisateur.Statut.EN_ATTENTE
        if commit:
            utilisateur.save()
            Adhesion.objects.create(utilisateur=utilisateur, espace=self.cleaned_data['espace'])
        return utilisateur
```

### La vue

```python
# comptes/views.py
from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView

from .forms import ConnexionForm, InscriptionForm


class AccueilView(TemplateView):
    """Page publique (index.html)."""
    template_name = 'comptes/accueil.html'


class InscriptionView(FormView):
    """Demander l'accès (inscription.html)."""

    template_name = 'comptes/inscription.html'
    form_class = InscriptionForm
    success_url = reverse_lazy('comptes:connexion')

    def form_valid(self, form):
        form.save()
        messages.success(self.request,
                         'Demande envoyée ! Tu recevras un e-mail dès qu\'un admin l\'aura validée.')
        return super().form_valid(form)
```

### Le template : relier les champs du HTML au formulaire

Les attributs `name` du HTML doivent correspondre aux champs du formulaire
(`first_name`, `last_name`, `email`, `espace`, `password1`, `password2`,
`charte`). C'est déjà le cas dans `inscription.html`. On garde le HTML de la
maquette et on y place les valeurs et les erreurs :

```django
<form class="formulaire formulaire--large" method="post" novalidate data-formulaire-inscription>
  {% csrf_token %}
  {% if form.non_field_errors %}
    <p class="formulaire__erreur" role="alert">{{ form.non_field_errors|join:" " }}</p>
  {% else %}
    <p class="formulaire__erreur" role="alert" hidden data-erreur></p>
  {% endif %}

  <div class="champ">
    <label class="champ__libelle" for="email">Adresse universitaire</label>
    <input class="champ__saisie" id="email" name="email" type="email"
           value="{{ form.email.value|default:'' }}"
           {% if form.email.errors %}aria-invalid="true"{% endif %}
           aria-describedby="email-aide" required />
    <p class="champ__aide" id="email-aide">
      {% if form.email.errors %}{{ form.email.errors.0 }}{% else %}uniquement @uha.fr{% endif %}
    </p>
  </div>
  …
  <select class="champ__saisie" id="espace" name="espace">
    {% for valeur, libelle in form.fields.espace.choices %}
      <option value="{{ valeur }}">{{ libelle }}</option>
    {% endfor %}
  </select>
```

Le CSS colore déjà en rouge un champ `aria-invalid="true"` et son aide :
**les erreurs du serveur ont exactement le même aspect que celles du JS**.

> **Pourquoi vérifier deux fois (JS et Python) ?** Le JS rend service
> (réponse immédiate), mais n'importe qui peut le contourner (désactiver le
> JS, envoyer la requête à la main). **Seule la vérification du serveur
> protège.**

## 3.3 Connexion et déconnexion

Django fournit `LoginView` et `AuthenticationForm`. On les **spécialise** par
héritage au lieu de tout réécrire :

```python
# comptes/forms.py (suite)
class ConnexionForm(AuthenticationForm):
    """Connexion par e-mail + mot de passe, avec des messages adaptés."""

    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': ('Adresse ou mot de passe incorrect, '
                          'ou compte encore en attente de validation.'),
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.est_suspendu:
            raise forms.ValidationError(
                'Ton compte est suspendu jusqu\'au %(date)s.',
                params={'date': user.suspendu_jusqu_au.strftime('%d/%m/%Y')},
                code='suspendu')
```

```python
# comptes/views.py (suite)
from django.contrib.auth.views import LoginView


class ConnexionMethodesView(TemplateView):
    """connexion.html : choix de la méthode."""
    template_name = 'comptes/connexion.html'


class ConnexionView(LoginView):
    """connexion-mot-de-passe.html."""
    template_name = 'comptes/connexion_mot_de_passe.html'
    authentication_form = ConnexionForm
    redirect_authenticated_user = True
```

⚠ `AuthenticationForm` nomme le champ d'identifiant **`username`**, même quand
l'identifiant est l'e-mail. Dans le template, renommez donc
`name="email"` en `name="username"` (gardez `type="email"`).
`FormulaireEntree` (dans `script.js`) trouve le champ par `[type="email"]` :
il continue de fonctionner.

```python
# comptes/urls.py
from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

app_name = 'comptes'

urlpatterns = [
    path('', views.AccueilView.as_view(), name='accueil'),
    path('connexion/', views.ConnexionMethodesView.as_view(), name='methodes'),
    path('connexion/mot-de-passe/', views.ConnexionView.as_view(), name='connexion'),
    path('deconnexion/', auth_views.LogoutView.as_view(), name='deconnexion'),
    path('inscription/', views.InscriptionView.as_view(), name='inscription'),
    path('invitation/<str:jeton>/', views.InvitationView.as_view(), name='invitation'),
]
```

**Déconnexion** : depuis Django 5, `LogoutView` n'accepte que `POST`, pour
qu'un simple lien ou une image piégée ne puisse pas vous déconnecter. Ajoutez
dans la marge (bloc `.marge__moi`) un petit formulaire :

```django
<form method="post" action="{% url 'comptes:deconnexion' %}">
  {% csrf_token %}
  <button class="btn btn--lien" type="submit">Se déconnecter</button>
</form>
```

**Mot de passe oublié** : Django fournit tout le parcours
(`PasswordResetView`, `PasswordResetDoneView`, `PasswordResetConfirmView`,
`PasswordResetCompleteView`). Il suffit d'ajouter les URL et quatre templates
dans le style « entrée ». En développement, l'e-mail s'affiche dans le
terminal (`EMAIL_BACKEND` console).

## 3.4 Les droits

Trois niveaux, comme dans la maquette :

| Niveau | Stocké dans | Peut |
|---|---|---|
| **Étudiant** | `Adhesion.role_espace = MEMBRE` | lire et écrire dans **ses** espaces, voter, signaler, valider la meilleure réponse de **ses** sujets |
| **Modérateur d'un espace** | `Adhesion.role_espace = MODERATEUR` | + épingler / verrouiller, traiter les signalements **de cet espace** |
| **Administrateur** | `Utilisateur.role_global = ADMIN` | tout : valider les inscriptions, gérer les utilisateurs et les espaces, voir l'identité des anonymes (tracé) |

Les questions de droits sont des **méthodes du modèle** (`user.est_membre(e)`,
`user.peut_moderer(e)`, `user.est_admin`, voir guide 2). Les vues ne font que
les appeler, au travers de **mixins** réutilisables :

```python
# comptes/permissions.py
"""Mixins de contrôle d'accès pour les vues basées sur des classes."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import get_object_or_404

from forum.models import Espace


class EspaceMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Vue liée à un espace (``slug`` dans l'URL) : réservée à ses membres.

    Les sous-classes disposent de ``self.espace``.
    """

    def get_espace(self):
        if not hasattr(self, '_espace'):
            self._espace = get_object_or_404(Espace, slug=self.kwargs['slug'])
        return self._espace

    @property
    def espace(self):
        return self.get_espace()

    def test_func(self):
        return self.request.user.est_admin or self.request.user.est_membre(self.espace)


class ModerateurMixin(EspaceMixin):
    """Réservé aux modérateurs de l'espace (et aux admins)."""

    def test_func(self):
        return self.request.user.peut_moderer(self.espace)


class AdminMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Réservé aux administrateurs (pages « salle des profs »)."""

    def test_func(self):
        return self.request.user.est_admin
```

Utilisation :

```python
class FilView(EspaceMixin, ListView):        # l'ordre compte : le mixin d'abord
    …
```

`LoginRequiredMixin` renvoie vers `LOGIN_URL` si personne n'est connecté.
`UserPassesTestMixin` répond **403 Interdit** si `test_func()` renvoie
`False`. Créez `templates/403.html` dans le style du site.

Dans les **templates**, on masque ce qu'un utilisateur ne peut pas faire :

```django
{% if user.est_admin %}<a class="nav-item" href="{% url 'moderation:tableau' %}">…Salle des profs</a>{% endif %}
```

⚠ Masquer un bouton **ne protège rien** : la vue doit **toujours** vérifier
elle-même. Le template n'est qu'un confort.

## 3.5 Suspension et dernière activité : un *middleware*

Un compte suspendu **pendant** sa session doit être déconnecté tout de suite.
Un middleware est exécuté à **chaque** requête :

```python
# comptes/middleware.py
"""Déconnecte les comptes suspendus et met à jour la dernière activité."""
from datetime import timedelta

from django.contrib.auth import logout
from django.utils import timezone


class ActiviteMiddleware:
    """Middleware « classe » : __init__ une fois, __call__ à chaque requête."""

    INTERVALLE = timedelta(minutes=5)   # évite d'écrire en base à chaque clic

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated:
            if user.est_suspendu:
                logout(request)
            else:
                maintenant = timezone.now()
                if not user.derniere_activite or maintenant - user.derniere_activite > self.INTERVALLE:
                    user.derniere_activite = maintenant
                    user.save(update_fields=['derniere_activite'])
        return self.get_response(request)
```

Ajoutez `'comptes.middleware.ActiviteMiddleware'` dans `MIDDLEWARE`,
**après** `AuthenticationMiddleware`. `derniere_activite` alimente la colonne
« Dernière activité » de la page Utilisateurs, et « en ligne » si elle date
de moins de 5 minutes.

## 3.6 Invitations (jeton à usage unique)

Le principe sert aussi pour le lien magique et la vérification d'e-mail :

1. générer un jeton **aléatoire et imprévisible** : `secrets.token_urlsafe(32)` ;
2. **n'enregistrer que son empreinte** SHA-256 (`jeton_hash`) : si la base
   fuite, les jetons ne sont pas utilisables ;
3. envoyer le jeton **en clair** dans le lien de l'e-mail ;
4. au clic : hacher le jeton reçu, chercher l'empreinte, vérifier l'expiration
   et l'usage unique.

```python
# comptes/services.py
"""Création et utilisation des invitations."""
import hashlib
import secrets
from datetime import timedelta

from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import Invitation


class ServiceInvitation:
    """Regroupe la logique des invitations (hors des vues)."""

    DUREE = timedelta(days=7)

    @staticmethod
    def empreinte(jeton):
        return hashlib.sha256(jeton.encode()).hexdigest()

    @classmethod
    def inviter(cls, request, email, espace):
        jeton = secrets.token_urlsafe(32)
        Invitation.objects.create(
            email_invite=email.lower(), espace=espace, invite_par=request.user,
            jeton_hash=cls.empreinte(jeton), expire_le=timezone.now() + cls.DUREE)
        lien = request.build_absolute_uri(reverse('comptes:invitation', args=[jeton]))
        send_mail('Ton invitation sur Agora',
                  f'Tu es invité·e dans {espace}. Crée ton compte : {lien}',
                  None, [email])

    @classmethod
    def retrouver(cls, jeton):
        """Renvoie l'invitation valide correspondant au jeton, ou None."""
        invitation = Invitation.objects.filter(jeton_hash=cls.empreinte(jeton)).first()
        return invitation if invitation and invitation.est_valide else None
```

`InvitationView` (une `FormView`) affiche un formulaire « choisis ton mot de
passe » si `ServiceInvitation.retrouver(jeton)` trouve une invitation. Sinon,
elle affiche « lien expiré ». À l'envoi, elle crée l'utilisateur **actif**,
son `Adhesion` et marque `invitation.utilisee_le`.

## 3.7 Bonus : le lien magique, sans table supplémentaire

Le MCD note que les jetons de lien magique sont « à garder hors MCD ». Django
fournit `TimestampSigner`, qui **signe** une valeur avec `SECRET_KEY` et lui
ajoute une date :

```python
from django.core import signing

signer = signing.TimestampSigner(salt='lien-magique')

# Envoi : on signe l'id ET la date de dernière connexion
jeton = signer.sign(f'{user.pk}:{user.last_login}')

# Clic sur le lien :
try:
    valeur = signer.unsign(jeton, max_age=15 * 60)   # « valable 15 min »
except signing.BadSignature:                          # falsifié ou expiré
    …
pk, derniere = valeur.split(':', 1)
user = Utilisateur.objects.get(pk=pk)
if str(user.last_login) == derniere:                  # usage unique : last_login change à la connexion
    login(request, user)
```

Personne ne peut fabriquer un jeton sans `SECRET_KEY`. Comme `last_login`
change à chaque connexion, un lien déjà utilisé ne marche plus.

## 3.8 Profil et photo (bonus)

- Vue `ProfilView(LoginRequiredMixin, UpdateView)` sur `first_name`,
  `last_name`, `pseudo`, `campus`, `photo`.
- `photo = models.FileField(upload_to='avatars/', blank=True,
  validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])])`, avec
  une taille maximale vérifiée dans `clean_photo()` du formulaire.
  **Pas d'`ImageField`** (Pillow est interdit).
- Le formulaire doit avoir `enctype="multipart/form-data"`.
- Dans les templates, l'avatar devient :
  `{% if u.photo %}<img class="avatar avatar--m" src="{{ u.photo.url }}" alt="">{% else %}<span class="avatar avatar--m">{{ u.initiales }}</span>{% endif %}`.

## 3.9 Tests à écrire pour ce guide

```python
# comptes/tests.py
from django.test import TestCase
from django.urls import reverse

from comptes.models import Utilisateur
from forum.models import Espace


class InscriptionTests(TestCase):
    def setUp(self):
        self.espace = Espace.objects.create(nom='ENSISA · 1A IR', slug='ensisa-1a-ir',
                                            type=Espace.Type.PROMO)

    def test_domaine_refuse(self):
        reponse = self.client.post(reverse('comptes:inscription'), {
            'first_name': 'A', 'last_name': 'B', 'email': 'a@gmail.com',
            'espace': self.espace.pk, 'password1': 'motdepasse-solide',
            'password2': 'motdepasse-solide', 'charte': 'on'})
        self.assertEqual(reponse.status_code, 200)        # formulaire réaffiché avec l'erreur
        self.assertFalse(Utilisateur.objects.filter(email='a@gmail.com').exists())

    def test_compte_en_attente_ne_peut_pas_se_connecter(self):
        Utilisateur.objects.create_user('lea@uha.fr', 'motdepasse-solide')   # statut par défaut : attente
        self.assertFalse(self.client.login(username='lea@uha.fr', password='motdepasse-solide'))
```

[← 2 · Modèles](02-modeles.md) · [Sommaire](README.md) · Suivant : [4 · Forum et API →](04-forum-et-api.md)
