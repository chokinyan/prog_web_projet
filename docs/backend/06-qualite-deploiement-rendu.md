# 6 · Qualité, mise en ligne et rendu

[← 5 · Modération](05-moderation.md) · [Sommaire](README.md)

> **État au 11/12** · **fait** : 55 tests, code prêt pour la production (WhiteNoise retiré). **Reste** : ouvrir le compte et déployer ([guide pas à pas](../METTRE_EN_LIGNE.md), qui remplace le §6.5), rapport et zip.
> Détail : [AVANCEMENT.md](../AVANCEMENT.md).

## 6.1 Style de code (consigne « clean code »)

**Python : PEP 8 / Google Python Style Guide**
- 4 espaces, lignes de 99 caractères au plus, `snake_case` pour les fonctions
  et variables, `CamelCase` pour les classes.
- Une **docstring** sur chaque module, classe et méthode publique, au format
  Google (`Args:`, `Returns:`, `Raises:`), comme dans les extraits de ces
  guides.
- Imports groupés : bibliothèque standard, puis Django, puis vos apps,
  séparés par une ligne vide.
- Pour vérifier, vous pouvez lancer un outil comme `pycodestyle` **sur votre
  machine**. C'est un outil de développement, pas une dépendance de
  l'application : ne l'ajoutez pas à `requirements.txt`. Dans le doute,
  demandez au professeur.

**JavaScript : Mozilla / Google JS Style Guide**
- `'use strict'`, `const`/`let` (jamais `var`), `===`, classes ES2015,
  commentaires JSDoc. `script.js` suit déjà ces règles. Le dépôt contient un
  `.prettierrc` (tabulations, guillemets simples) pour formater le JS de
  façon homogène.

**Nommage** : le projet est en français (modèles, vues, classes CSS,
variables JS). Restez cohérents et n'introduisez pas de noms anglais au
milieu.

## 6.2 Tests

Django fournit tout (`django.test.TestCase`, client HTTP de test, base de
données créée puis détruite). Les tests les plus utiles pour ce projet,
proposés dans les guides précédents :

| Guide | Test | Ce qu'il prouve |
|---|---|---|
| 3 | inscription avec `@gmail.com` refusée | la règle « adresses universitaires » |
| 3 | compte en attente ne peut pas se connecter | la validation par l'admin |
| 4 | le JSON ne contient pas le nom réel d'un anonyme | la promesse d'anonymat |
| 4 | un non-membre reçoit 403 sur l'API | le cloisonnement des espaces |
| 4 | voter deux fois annule le vote | la règle d'un vote par personne |
| 5 | un étudiant reçoit 403 sur le tableau de bord | les droits admin |
| 5 | « Suspendre » suspend, clôt les signalements et trace l'audit | la modération |

```bash
python manage.py test
```

> Les extraits de code des guides 2 à 5 ont été **assemblés et exécutés**
> dans un projet Django 6.1 de test (`check`, migrations, commande
> `donnees_demo`, tests ci-dessus) avant d'être publiés ici. Les noms de
> fichiers en tête de chaque bloc (`# forum/api.py`) indiquent où les placer.
> Les extraits sans nom de fichier sont des fragments à intégrer.

## 6.3 Sécurité : ce que Django fait pour vous, et ce qu'il vous reste à faire

| Risque | Protection | Votre part |
|---|---|---|
| Injection SQL | l'ORM échappe les paramètres | ne jamais construire de SQL avec des f-strings |
| XSS (script injecté dans un message) | les templates échappent `{{ }}` ; `script.js` utilise `textContent` | ne jamais utiliser `|safe` ni `innerHTML` sur du texte d'utilisateur |
| CSRF | `CsrfViewMiddleware` | `{% csrf_token %}` dans chaque formulaire POST, en-tête `X-CSRFToken` dans `fetch` |
| Mots de passe | hachage PBKDF2 (`set_password`) | ne jamais stocker ni afficher un mot de passe |
| Accès non autorisé | `LoginRequiredMixin`, `UserPassesTestMixin` | vérifier les droits **dans chaque vue**, y compris l'API |
| Jetons d'invitation | `secrets`, `hashlib`, `signing` | ne stocker que l'empreinte |
| Fichiers envoyés | `FileField` | vérifier extension et taille, servir `media/` sans exécution |
| Clickjacking | `XFrameOptionsMiddleware` | rien |

Lancez `python manage.py check --deploy` avant la mise en ligne. Il liste les
réglages manquants.

## 6.4 Réglages de production

Les réglages lus dans l'environnement (guide 1) permettent de garder **le
même** `settings.py` en local et en ligne :

```bash
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
export DJANGO_DEBUG=0
export DJANGO_ALLOWED_HOSTS=votre-domaine.example
```

À ajouter dans `settings.py`, actif seulement quand `DEBUG` est faux :

```python
if not DEBUG:
    SESSION_COOKIE_SECURE = True      # cookies envoyés seulement en HTTPS
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    CSRF_TRUSTED_ORIGINS = [f'https://{hote}' for hote in ALLOWED_HOSTS]
```

Avec `DEBUG = False`, Django ne sert plus les fichiers statiques. Il faut
donc les rassembler, puis laisser le serveur web les servir :

```bash
python manage.py collectstatic      # copie frontend/assets (et l'admin) dans staticfiles/
```

Créez aussi `templates/404.html`, `403.html` et `500.html` dans le style du
cahier.

## 6.5 Mettre l'application en ligne

L'énoncé demande que l'application « tourne sur un serveur ». Deux options
simples, **sans dépendance Python en plus de Django** :

### Option A · PythonAnywhere (recommandée, gratuite)

1. Créer un compte, ouvrir une console *Bash*, puis
   `git clone <votre dépôt>`.
2. `python3 -m venv ~/venv && source ~/venv/bin/activate && pip install -r backend/requirements.txt`
3. Onglet **Web** → *Add a new web app* → *Manual configuration* → choisir
   la version de Python. Renseigner le *virtualenv* (`~/venv`) et le *source
   code* (`…/backend`).
4. Éditer le fichier WSGI proposé : ajouter le chemin de `backend` à
   `sys.path`, puis `os.environ['DJANGO_SETTINGS_MODULE'] =
   'prog_web.settings'` et les variables du §6.4.
5. Section **Static files** : URL `/static/` → dossier
   `…/backend/staticfiles`, URL `/media/` → `…/backend/media`.
6. `python manage.py migrate && python manage.py collectstatic && python manage.py donnees_demo`, puis **Reload**.

L'adresse obtenue (`https://<login>.pythonanywhere.com`) est celle à mettre
dans le rendu.

### Option B · un serveur (VPS ou serveur de l'école)

Le schéma classique est : **nginx** (HTTPS, fichiers statiques et médias) →
un serveur d'application WSGI (Gunicorn ou uWSGI) → Django. Gunicorn et uWSGI
sont des paquets Python : **demandez au professeur s'ils sont acceptés** avant
de partir sur cette option, ou préférez l'option A.

> `runserver` ne doit **pas** servir de serveur de production : il est fait
> pour le développement (un seul processus, pas de sécurité renforcée).

### Base de données

sqlite suffit pour la démonstration (quelques dizaines d'utilisateurs). Ne
versionnez pas `db.sqlite3` : la commande `donnees_demo` recrée les données
partout.

## 6.6 Git à trois

- Une branche par fonctionnalité (`comptes-inscription`, `forum-api`,
  `moderation-decisions`…), fusionnée dans `main` par une *pull request*
  relue par un autre membre.
- Des commits petits, avec un message qui dit **pourquoi** (« Valider les
  inscriptions en lot depuis le tableau de bord »).
- Les migrations sont versionnées. Si deux branches créent une migration dans
  la même app, `python manage.py makemigrations --merge` les réconcilie.
- Le rapport demande « qui a fait quoi » : l'historique Git en est la preuve.

## 6.7 Le rendu (avant le 13/12/2026, 23 h 59, sur Moodle)

**Le zip**, nommé avec les noms des trois étudiants
(ex. `NOM1_NOM2_NOM3_projet_web.zip`), contient :

- le code (dossier du dépôt, **sans** `.venv/`, `db.sqlite3`, `media/`,
  `staticfiles/`, `__pycache__/`) ;
- le **rapport** ;
- l'**adresse du serveur** où l'application tourne (dans le rapport et dans
  le `README.md`), avec un compte de démonstration étudiant et un compte
  admin.

**Le rapport** : une section **par fonctionnalité**, avec les quatre éléments
demandés :

| Élément | Exemple pour « Rafraîchissement des réponses » |
|---|---|
| Intitulé | Rafraîchissement automatique de la discussion |
| Qui | Prénom C (API), Prénom B (JS) |
| Capture | deux navigateurs côte à côte, la réponse apparue à droite |
| Explication | `FilReponses` interroge `GET /api/sujets/<id>/reponses/?depuis=<id>` toutes les 5 s ; la vue renvoie les réponses d'id supérieur en JSON, avec l'anonymat appliqué côté serveur ; pas de WebSockets car Channels est interdit et l'interrogation suffit à cette échelle |

Fonctionnalités à couvrir au minimum : inscription, connexion/déconnexion,
validation des comptes, droits (étudiant / modérateur / admin), espaces
(salons), sujets et réponses, rafraîchissement, votes et meilleure réponse,
anonymat, signalement et modération, journal d'audit, tableau de bord, mode
jour/nuit, responsive / mobile, accessibilité clavier. Ajoutez les bonus
réalisés.

Pour les pages HTML et le JavaScript, reprenez les explications de
[`../EXPLICATION_PAGES.md`](../EXPLICATION_PAGES.md).

## 6.8 La soutenance (18/12/2026 : 3 min + questions sur le code)

3 minutes, c'est court. Un scénario qui montre l'essentiel :

1. (30 s) Accueil → connexion d'un étudiant → fil de la promo.
2. (60 s) Deux navigateurs côte à côte : publier une réponse **anonyme** →
   elle apparaît chez l'autre, sans nom.
3. (60 s) La signaler → se connecter en admin → signalements → l'identité
   réelle apparaît (« consultation tracée ») → « Retirer le post ».
4. (30 s) Bascule jour/nuit, vue mobile.

Questions probables du jury, et où trouver la réponse :

| Question | Réponse dans |
|---|---|
| Comment marche le rafraîchissement ? | guide 4 §4.5–4.6 |
| Comment garantissez-vous l'anonymat ? | guide 2 §2.2, guide 4 §4.4 |
| Qu'est-ce qui empêche un étudiant d'accéder à l'admin ? | guide 3 §3.4 |
| Pourquoi l'héritage `Publication` ? | guide 2 §2.1 |
| Comment évitez-vous les failles XSS / CSRF ? | §6.3 |
| Où est l'orienté objet en JS ? | `EXPLICATION_PAGES.md` §4 |
| Pourquoi un sprite SVG / l'API popover / des attributs `data-*` ? | `EXPLICATION_PAGES.md` §2–4 |

[← 5 · Modération](05-moderation.md) · [Sommaire](README.md)
