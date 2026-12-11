# 1 · Installation, structure et templates

[← Sommaire](README.md) · Suivant : [2 · Modèles →](02-modeles.md)

> **État au 10/12** · **fait** : apps, templates, fichiers statiques, modèle utilisateur. **Reste** : réglages de production, nettoyage des templates. Le gabarit commun s'appelle `templates/head.html`.
> Détail : [AVANCEMENT.md](../AVANCEMENT.md).

## 1.1 Environnement

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install "django==6.1.*"
pip freeze > requirements.txt      # doit contenir Django (et asgiref, sqlparse), rien d'autre
```

Ajoutez `.venv/`, `db.sqlite3`, `media/`, `staticfiles/` et `__pycache__/` à
`.gitignore`.

## 1.2 Créer les apps

```bash
python manage.py startapp comptes
python manage.py startapp forum
python manage.py startapp moderation
```

Structure visée :

```text
backend/
├── manage.py
├── requirements.txt
├── prog_web/               # configuration du projet
│   ├── settings.py
│   └── urls.py             # inclut les urls de chaque app
├── comptes/
│   ├── models.py  forms.py  views.py  urls.py  admin.py  permissions.py
│   └── templates/comptes/connexion.html, inscription.html, …
├── forum/
│   ├── models.py  forms.py  views.py  api.py  urls.py  admin.py
│   ├── management/commands/donnees_demo.py
│   └── templates/forum/fil.html, sujet.html
├── moderation/
│   ├── models.py  services.py  views.py  urls.py  admin.py
│   └── templates/moderation/tableau_de_bord.html, utilisateurs.html, signalements.html
└── templates/              # gabarits communs à tout le site
    ├── base.html
    ├── base_entree.html
    ├── base_app.html
    └── partiels/marge_etudiant.html, marge_admin.html, barre_mobile.html, onglets_mobile.html, sujet_carte.html, reponse.html
```

## 1.3 Réglages (`prog_web/settings.py`)

Les lignes à ajouter ou modifier :

```python
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR.parent / 'frontend'

# Jamais de secret dans Git : lu dans l'environnement en production.
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-seulement-a-changer')
DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Nos apps
    'comptes',
    'forum',
    'moderation',
]

# Modèle d'utilisateur personnalisé : À FAIRE AVANT LA PREMIÈRE MIGRATION.
AUTH_USER_MODEL = 'comptes.Utilisateur'
LOGIN_URL = 'comptes:connexion'
LOGIN_REDIRECT_URL = 'forum:accueil'
LOGOUT_REDIRECT_URL = 'comptes:accueil'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],      # gabarits communs
        'APP_DIRS': True,                       # + templates/ de chaque app
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'forum.context_processors.navigation',   # espaces de la marge (voir §1.6)
            ],
        },
    },
]

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Europe/Paris'
USE_I18N = True
USE_TZ = True

# Fichiers statiques : on sert directement frontend/assets.
STATIC_URL = 'static/'
STATICFILES_DIRS = [FRONTEND_DIR / 'assets']    # → /static/css/style.css, /static/js/script.js
STATIC_ROOT = BASE_DIR / 'staticfiles'           # rempli par collectstatic en production

# Fichiers envoyés par les utilisateurs (pièces jointes, photos de profil)
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# E-mails : affichés dans le terminal en développement.
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'Agora <ne-pas-repondre@agora.example>'

# Domaine universitaire accepté à l'inscription (repli si la table DomaineMail est vide)
AGORA_DOMAINES_PAR_DEFAUT = ['uha.fr']
```

> **Pourquoi `AUTH_USER_MODEL` tout de suite ?** Django ne permet pas de
> changer de modèle utilisateur une fois les tables créées. Si vous avez
> déjà lancé `migrate`, supprimez `db.sqlite3` avant de continuer.

## 1.4 Les URL

`prog_web/urls.py` :

```python
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('django-admin/', admin.site.urls),        # admin technique de Django
    path('', include('comptes.urls')),             # /, /connexion/, /inscription/…
    path('', include('forum.urls')),               # /espaces/…, /sujets/…, /api/…
    path('moderation/', include('moderation.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)  # DEBUG seulement
```

On renomme l'admin Django en `django-admin/` pour ne pas le confondre avec
**nos** pages d'administration (`/moderation/…`), qui reprennent la maquette.
L'admin Django reste très utile pour déboguer.

Chaque app a un `app_name`, ce qui permet d'écrire `{% url 'forum:sujet' pk=7 %}` :

```python
# forum/urls.py
from django.urls import path
from . import api, views

app_name = 'forum'

urlpatterns = [
    path('fil/', views.AccueilView.as_view(), name='accueil'),
    path('espaces/<slug:slug>/', views.FilView.as_view(), name='fil'),
    path('espaces/<slug:slug>/nouveau/', views.CreerSujetView.as_view(), name='creer_sujet'),
    path('sujets/<int:pk>/', views.SujetView.as_view(), name='sujet'),
    path('sujets/<int:pk>/meilleure/<int:reponse_pk>/', views.ValiderReponseView.as_view(), name='valider'),
    # API JSON utilisée par script.js
    path('api/sujets/<int:pk>/reponses/', api.ReponsesApi.as_view(), name='api_reponses'),
    path('api/publications/<int:pk>/vote/', api.VoteApi.as_view(), name='api_vote'),
]
```

## 1.5 Des pages HTML aux templates

C'est l'étape la plus mécanique. On ne réécrit pas les pages : on les
**découpe**.

### a) `templates/base.html` : ce qui est commun à toutes les pages

```django
{% load static %}<!doctype html>
<html lang="fr">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{% block titre %}Agora{% endblock %} · Agora</title>
    <link rel="stylesheet" href="{% static 'css/style.css' %}" />
    <script src="{% static 'js/script.js' %}" defer></script>
  </head>
  <body>
    <a class="evitement" href="#contenu">Aller au contenu</a>
    {% block corps %}{% endblock %}
    {% block dialogues %}{% endblock %}
  </body>
</html>
```

### b) `templates/base_app.html` : le gabarit « application »

```django
{% extends 'base.html' %}
{% block corps %}
<div class="app">
  {% block marge %}{% include 'partiels/marge_etudiant.html' %}{% endblock %}
  <div class="app__principal">
    {% block barre_haut %}{% include 'partiels/barre_haut_recherche.html' %}{% endblock %}
    {% include 'partiels/barre_mobile.html' %}
    {% include 'partiels/messages.html' %}
    <main class="page {% block classes_page %}{% endblock %}" id="contenu">
      {% block contenu %}{% endblock %}
    </main>
    {% include 'partiels/onglets_mobile.html' %}
  </div>
</div>
{% endblock %}
```

### c) Une page = un template qui remplit les blocs

```django
{# forum/templates/forum/fil.html #}
{% extends 'base_app.html' %}
{% block titre %}{{ espace.nom }}{% endblock %}
{% block contenu %}
  <div class="page__colonne">
    <div class="entete">
      <div class="entete__titres">
        <p class="entete__date">{% now "l j F" %}</p>
        <h1 class="entete__titre">{{ espace.nom }}</h1>
        <p class="entete__sous-titre">espace privé · {{ espace.nb_membres }} membres · {{ espace.nb_moderateurs }} modérateurs</p>
      </div>
      …
    </div>
    <div data-liste-sujets>
      {% for sujet in sujets %}
        {% include 'partiels/sujet_carte.html' %}
      {% empty %}
        <p class="liste-vide note">rien par ici… pour l'instant !</p>
      {% endfor %}
    </div>
  </div>
  <aside class="page__cote">…</aside>
{% endblock %}
```

### d) Les remplacements à faire partout

| Dans le HTML statique                      | Dans le template                                                    |
| ------------------------------------------ | ------------------------------------------------------------------- |
| `href="assets/css/style.css"`            | `href="{% static 'css/style.css' %}"` (dans `base.html`)        |
| `<use href="assets/css/icons.svg#bell">` | `<use href="{% static 'css/icons.svg' %}#bell">`                  |
| `href="fil.html"`                        | `href="{% url 'forum:fil' slug=espace.slug %}"`                   |
| `href="sujet.html"`                      | `href="{{ sujet.get_absolute_url }}"`                             |
| texte en dur (« Lucas M. », « 12 »)    | `{{ sujet.nom_affiche }}`, `{{ sujet.score }}`                  |
| « il y a 3 h »                           | `il y a {{ sujet.cree_le\|timesince }}`                            |
| `aria-current="page"` en dur             | `{% if espace == espace_courant %}aria-current="page"{% endif %}` |
| `<form … method="get">`                 | `<form method="post" action="{% url … %}">{% csrf_token %}`      |

> `script.js` lit le chemin du sprite d'icônes sur une icône déjà présente
> dans la page (`Outils.cheminSprite()`). Il fonctionne donc sans
> modification avec `/static/css/icons.svg`.

Les **partiels** (`{% include %}`) évitent de répéter la marge dans six
fichiers, et un composant (`partiels/reponse.html`) peut servir à la fois à
la page et à une boucle. L'`include` voit les variables du template parent :
dans la boucle `{% for reponse in reponses %}`, `partiels/reponse.html` peut
utiliser `{{ reponse }}` directement.

### e) Messages flash

Après une action (« Sujet publié »), on utilise `django.contrib.messages`.
`partiels/messages.html` les affiche dans le style des annonces de
`script.js` :

```django
{% if messages %}
<div class="annonces" role="status">
  {% for message in messages %}<p class="annonce">{{ message }}</p>{% endfor %}
</div>
{% endif %}
```

## 1.6 Données présentes sur toutes les pages : un *context processor*

La marge affiche les espaces et les cours de l'utilisateur connecté sur
**chaque** page. Plutôt que de les ajouter dans chaque vue :

```python
# forum/context_processors.py
"""Variables disponibles dans tous les templates."""


def navigation(request):
    """Ajoute les espaces de l'utilisateur pour la marge.

    Args:
        request: la requête HTTP en cours.

    Returns:
        dict: ``mes_espaces`` (QuerySet) ou un dict vide si personne n'est connecté.
    """
    if not request.user.is_authenticated:
        return {}
    return {
        'mes_espaces': request.user.espaces.order_by('nom'),
    }
```

`partiels/marge_etudiant.html` fait alors `{% for e in mes_espaces %}`.

## 1.7 Vérifier

```bash
python manage.py runserver
```

L'accueil (template `comptes/accueil.html`, simple copie de `index.html` avec
`{% static %}`) doit s'afficher **avec** son style et ses icônes. Si les
icônes manquent, vérifiez `STATICFILES_DIRS` et que `DEBUG = True` (en
développement, `runserver` sert les fichiers statiques).

[← Sommaire](README.md) · Suivant : [2 · Modèles →](02-modeles.md)
