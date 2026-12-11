# Projet de programmation Web

Projet réalisé dans le cadre du cours de Programmation Web (ENSISA, année
2026-2027).

## Présentation

Le projet consiste à développer une application Web avec **Django côté serveur**
et **JavaScript côté client**. Le sujet proposé dans l'énoncé est un chat
centralisé avec des salons de discussion.

L'application doit notamment permettre l'inscription et la connexion des
utilisateurs, gérer les droits et proposer des outils de modération. Les
fonctionnalités complémentaires (par exemple les profils, les émojis ou le mode
jour/nuit) sont à définir par le groupe.

Notre application s'appelle **Agora** : un forum fermé pour les étudiants de
l'ENSISA. Un *espace* (ENSISA · 1A IR, Vie associative…) joue le rôle d'un
salon, et les réponses d'un sujet sont les messages du chat. Elles se
rafraîchissent sans recharger la page.

> **État au 11 décembre 2026 :** les comptes, le forum, la modération et
> l'administration sont reliés à la base de données. Le site n'est pas encore
> en ligne.

## Technologies

- Python et Django pour le serveur
- JavaScript pour le client
- JQuery et Bootstrap peuvent être utilisés conformément aux consignes du cours

L'énoncé interdit les autres bibliothèques et frameworks.

## Structure du dépôt

```text
.
├── backend/            # Le site : projet Django
│   ├── prog_web/       #   réglages et routes
│   ├── comptes/        #   utilisateurs, inscription, connexion
│   ├── forum/          #   espaces, sujets, réponses, votes
│   ├── moderation/     #   signalements, audit, administration
│   ├── static/         #   CSS, JavaScript, images utilisés par le site
│   └── templates/      #   gabarit commun (head.html)
├── frontend/           # Maquette HTML statique d'origine (référence visuelle)
├── docs/
│   ├── AVANCEMENT.md          # Où on en est, en une page
│   ├── a_faire/               # Les tâches restantes, une fiche par sujet
│   ├── code/                  # Documentation du code existant
│   ├── DEMARRER.md            # Installation, comptes, dépannage
│   ├── EXPLICATION_PAGES.md   # Explication de chaque page HTML et du JS
│   └── backend/               # Guides pour implémenter le back-end
├── requirements.txt
└── Projet.pdf          # Énoncé du projet
```

## Documentation

- [**Avancement : où on en est**](docs/AVANCEMENT.md)
- [Documentation du code](docs/code/README.md)
- [Installer, lancer, dépanner](docs/DEMARRER.md)
- [Explication des pages HTML, du CSS et du JavaScript](docs/EXPLICATION_PAGES.md)
- [Implémenter le back-end Django (6 guides)](docs/backend/README.md)

## Voir le front-end

Les icônes sont dans un sprite SVG, qui ne se charge pas en `file://`. Il faut
lancer un petit serveur depuis la racine du dépôt :

```bash
python3 -m http.server 8765 --directory frontend
```

puis ouvrir [http://localhost:8765/](http://localhost:8765/).

## Installation et lancement

Depuis la racine du dépôt :

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
python backend/manage.py migrate
```

```bash
python backend/manage.py donnees_demo
```

```bash
python backend/manage.py runserver
```

Le site est à l'adresse [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

La base `db.sqlite3` n'est **pas** partagée par Git : `donnees_demo` crée chez
chacun les deux mêmes comptes de test (voir
[`docs/DEMARRER.md`](docs/DEMARRER.md#les-comptes-de-démonstration)).

Pour créer un compte administrateur (avec une adresse en `@uha.fr`) :

```bash
python backend/manage.py createsuperuser
```

L'interface d'administration est à [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/).

## Travail d'équipe et rendu

Le projet est à réaliser en trinôme. Le rendu demandé comprend le code, un
rapport présentant les fonctionnalités (avec captures d'écran et explications)
et l'adresse du serveur hébergeant l'application. Consultez [Projet.pdf](Projet.pdf)
pour les consignes complètes et les échéances.
