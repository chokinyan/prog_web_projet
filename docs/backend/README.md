# Implémenter le back-end Django d'Agora

Ce dossier explique **comment brancher le front-end (`frontend/`) sur un
serveur Django**, en respectant les consignes de `Projet.pdf`. Il ne contient
pas de code tout fait à recopier, mais un plan, des explications et des
extraits commentés. Le but est que chaque membre du trinôme comprenne ce qu'il
écrit et puisse le défendre devant le jury.

## Les guides, dans l'ordre

| # | Fichier | Ce qu'on y apprend |
|---|---|---|
| 1 | [01-installation-et-structure.md](01-installation-et-structure.md) | environnement, apps Django, réglages, passer des pages HTML aux **templates** |
| 2 | [02-modeles.md](02-modeles.md) | traduire le **MCD** de la maquette en modèles Django, migrations, admin, données de test |
| 3 | [03-comptes-et-droits.md](03-comptes-et-droits.md) | **inscription**, **connexion**, validation par un admin, invitations, **droits** (étudiant / modérateur / admin) |
| 4 | [04-forum-et-api.md](04-forum-et-api.md) | espaces (= salons), sujets, réponses, votes ; **API JSON** et **rafraîchissement** de la discussion en JavaScript |
| 5 | [05-moderation.md](05-moderation.md) | **signalements**, décisions, **journal d'audit**, tableau de bord et pages admin |
| 6 | [06-qualite-deploiement-rendu.md](06-qualite-deploiement-rendu.md) | style PEP 8, tests, sécurité, **mise en ligne**, rapport et rendu Moodle |

À lire avant : [../EXPLICATION_PAGES.md](../EXPLICATION_PAGES.md), qui décrit
chaque page HTML et le JavaScript.

## Les contraintes de l'énoncé, et ce qu'elles impliquent

| Consigne (`Projet.pdf`) | Conséquence pour le back-end |
|---|---|
| Django côté serveur, JavaScript côté client | Les pages sont des **templates Django** ; le JS ne fait que du rendu dynamique (votes, rafraîchissement…) |
| Seuls Django, jQuery et Bootstrap sont autorisés | **Aucun** `pip install` en plus de Django : pas de Django REST Framework, pas d'allauth, pas de Channels, pas de Pillow. Tout se fait avec Django et la bibliothèque standard Python (`json`, `csv`, `secrets`, `hashlib`…) |
| « Pensez objet » | Vues **basées sur des classes** (`View`, `ListView`, `DetailView`, `FormView`…), modèles avec **méthodes métier** (`sujet.peut_etre_modifie_par(user)`), petites classes de service (`JournalAudit`) |
| Code propre, commenté, PEP 8 / Google Python Style | docstrings sur chaque classe et méthode, noms explicites, une app = un domaine |
| « Simple is beautiful » | sqlite en développement, rafraîchissement par **interrogation périodique** (`fetch` toutes les 5 s) plutôt que des WebSockets |
| Inscription et connexion | app `comptes` ([guide 3](03-comptes-et-droits.md)) |
| Gestion des droits, compte admin | rôles global et par espace, mixins de permission ([guide 3](03-comptes-et-droits.md)) |
| Fonction de modération | app `moderation` ([guide 5](05-moderation.md)) |
| Rafraîchissement de la fenêtre de chat | API JSON + `FilReponses.rafraichir()` ([guide 4](04-forum-et-api.md)) |
| Application hébergée sur un serveur | [guide 6](06-qualite-deploiement-rendu.md) |
| Rendu avant le 13/12/2026, soutenance le 18/12/2026 | voir la feuille de route ci-dessous |

> **Les méthodes de connexion CAS, Microsoft, clé d'accès et lien magique**
> de la maquette demandent soit des bibliothèques externes, soit un accès au
> CAS de l'UHA que vous n'aurez pas. On implémente **e-mail + mot de passe**,
> et éventuellement le **lien magique** (faisable avec Django seul, voir
> guide 3). Les autres boutons restent affichés comme « bientôt
> disponible » : dites-le dans le rapport.

## Architecture en un coup d'œil

```text
Navigateur                                   Serveur Django
──────────                                   ──────────────
page HTML (template) ◄──── GET /espaces/1a-ir/ ────  forum.views.FilView
   │                                                      │ lit Sujet, Espace…
   │ script.js                                            ▼
   ├── clic « vote » ───── POST /api/publications/12/vote/ ──► forum.api.VoteApi ──► Vote
   ├── toutes les 5 s ──── GET  /api/sujets/7/reponses/?depuis=42 ──► forum.api.ReponsesApi
   └── « Publier » ─────── POST /api/sujets/7/reponses/ ──► forum.api.ReponsesApi ──► Reponse
                                                                │
formulaires classiques (connexion, inscription, signaler…) ─────┘ POST + redirection
```

Trois apps Django, un domaine chacune :

| App | Modèles | Pages |
|---|---|---|
| `comptes` | `Utilisateur`, `Etablissement`, `DomaineMail`, `Campus`, `Invitation`, `IdentiteExterne`, `CleAcces` | accueil, connexion, inscription, profil |
| `forum` | `Espace`, `Adhesion`, `Cours`, `Publication`, `Sujet`, `Reponse`, `Vote`, `PieceJointe` | fil, sujet + API JSON |
| `moderation` | `Signalement`, `EntreeAudit` | tableau de bord, utilisateurs, signalements |

## Feuille de route conseillée (et répartition à trois)

Les dates partent d'aujourd'hui, le **5 décembre 2026**. Le rendu est le
**13 décembre à 23 h 59**. C'est court : visez d'abord le **minimum qui
marche**, puis ajoutez.

| Étape | Contenu | Qui (suggestion) | Fini quand… |
|---|---|---|---|
| 1 · Socle (½ j) | apps, réglages, `base.html`, fichiers statiques servis | A | `runserver` affiche l'accueil avec son CSS |
| 2 · Modèles (½ j) | modèles du guide 2, migrations, admin Django, commande de données de démo | B | on voit les sujets de démo dans `/admin/` |
| 3 · Comptes (1 j) | inscription, connexion, déconnexion, validation admin, mixins de droits | A | un compte `@uha.fr` s'inscrit, l'admin le valide, il se connecte |
| 4 · Forum (1 j) | fil, sujet, création de sujet, réponse, vote | B | on discute à deux navigateurs |
| 5 · Temps réel (½ j) | API JSON + rafraîchissement JS | C | une réponse postée dans un navigateur apparaît dans l'autre en ≤ 5 s |
| 6 · Modération (1 j) | signaler, file de signalements, décisions, audit, tableau de bord | C | un signalement est traité de bout en bout |
| 7 · Mise en ligne (½ j) | déploiement, `DEBUG = False`, tests | A | l'URL publique marche |
| 8 · Rapport (en continu) | une fiche par fonctionnalité : intitulé, qui, capture, explication | tous | le zip est sur Moodle |

Bonus si le temps le permet : profils avec photo, création d'espaces par
l'admin, invitations par e-mail, lien magique, multilingue (`gettext`),
pièces jointes, notifications.

## Check-list finale

- [ ] `python manage.py check --deploy` sans erreur grave
- [ ] `python manage.py test` passe
- [ ] Aucun paquet autre que Django dans `requirements.txt`
- [ ] Chaque vue qui modifie des données exige `POST` + jeton CSRF
- [ ] Chaque vue vérifie **qui** fait l'action (membre de l'espace, modérateur…)
- [ ] Le nom réel d'un auteur anonyme n'est **jamais** envoyé au navigateur d'un étudiant (HTML **et** JSON)
- [ ] Les mots de passe et jetons ne sont stockés que hachés
- [ ] `SECRET_KEY` hors du dépôt Git, `DEBUG = False` en ligne
- [ ] Rapport : une section par fonctionnalité, avec auteur et capture
- [ ] Le zip porte les noms des trois étudiants et contient l'adresse du serveur
