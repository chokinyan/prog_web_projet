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

> Le **front-end** (`frontend/`) est terminé : pages HTML/CSS/JS statiques
> reprises de la maquette Figma. Le **back-end** Django est encore à l'état de
> squelette. La marche à suivre est dans [`docs/backend/`](docs/backend/README.md).

## Technologies

- Python et Django pour le serveur
- JavaScript pour le client
- JQuery et Bootstrap peuvent être utilisés conformément aux consignes du cours

L'énoncé interdit les autres bibliothèques et frameworks.

## Structure du dépôt

```text
.
├── backend/
│   ├── manage.py
│   └── prog_web/       # Configuration et routes Django
├── frontend/           # Pages HTML, CSS (assets/css) et JavaScript (assets/js)
├── docs/
│   ├── EXPLICATION_PAGES.md   # Explication de chaque page HTML et du JS
│   └── backend/               # Guides pour implémenter le back-end Django
└── Projet.pdf          # Énoncé du projet
```

## Documentation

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

Initialisez la base de données puis démarrez le serveur de développement :

```bash
cd backend
python manage.py migrate
python manage.py runserver
```

Le site sera accessible à l'adresse [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Pour créer un
compte administrateur Django :

```bash
python manage.py createsuperuser
```

L'interface d'administration est disponible à [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/).

## Travail d'équipe et rendu

Le projet est à réaliser en trinôme. Le rendu demandé comprend le code, un
rapport présentant les fonctionnalités (avec captures d'écran et explications)
et l'adresse du serveur hébergeant l'application. Consultez [Projet.pdf](Projet.pdf)
pour les consignes complètes et les échéances.
