# Explication du front-end, page par page

Ce document explique comment chaque page HTML du dossier `frontend/` a été
construite, à partir de la maquette Figma « Forum étudiant fermé — ENSISA ».
Il est écrit pour que chaque membre du trinôme puisse répondre aux questions du
jury sur le code.

Sommaire :

1. [Vue d'ensemble](#1-vue-densemble)
2. [Principes communs à toutes les pages](#2-principes-communs-à-toutes-les-pages)
3. [Le CSS : organisation et conventions](#3-le-css--organisation-et-conventions)
4. [Le JavaScript : `script.js`](#4-le-javascript--scriptjs)
5. [Les pages, une par une](#5-les-pages-une-par-une)
   - [`index.html` · Accueil public](#51-indexhtml--accueil-public)
   - [`connexion.html` · Choix de la méthode](#52-connexionhtml--choix-de-la-méthode-de-connexion)
   - [`connexion-mot-de-passe.html`](#53-connexion-mot-de-passehtml--connexion-par-mot-de-passe)
   - [`inscription.html` · Demander l'accès](#54-inscriptionhtml--demander-laccès)
   - [`fil.html` · Fil d'un espace](#55-filhtml--fil-dun-espace-le--salon-)
   - [`sujet.html` · Un sujet et ses réponses](#56-sujethtml--un-sujet-et-ses-réponses)
   - [`admin-tableau-de-bord.html`](#57-admin-tableau-de-bordhtml)
   - [`admin-utilisateurs.html`](#58-admin-utilisateurshtml)
   - [`admin-signalements.html`](#59-admin-signalementshtml--modération)
6. [Tester le front-end](#6-tester-le-front-end)
7. [Correspondance avec le cahier des charges](#7-correspondance-avec-le-cahier-des-charges)

> **Depuis l'intégration dans Django**, le site utilise les templates de
> `backend/` ; `frontend/` reste la version statique d'origine. Les
> explications ci-dessous valent pour les deux, avec `{% static %}` et
> `{% url %}` à la place des chemins relatifs.
>
> | Page statique | Template Django | URL |
> |---|---|---|
> | `index.html` | `forum/templates/index.html` | `/` |
> | `connexion.html` | `comptes/templates/connexion.html` | `/connexion/` |
> | `connexion-mot-de-passe.html` | `comptes/templates/connexion-mot-de-passe.html` | `/connexion/mot-de-passe/` |
> | `inscription.html` | `comptes/templates/comptes/inscription.html` | `/inscription/` |
> | `fil.html` | `forum/templates/fil.html` | `/fil/` |
> | `sujet.html` | `comptes/templates/sujet.html` | `/sujet/` |
> | `admin-*.html` | `moderation/templates/admin-*.html` | `/moderation/…` |
>
> CSS et JavaScript utilisés par le site : `backend/static/assets/`.

---

## 1. Vue d'ensemble

```text
frontend/
├── index.html                      # 00 · Accueil (site public)
├── connexion.html                  # 01 · Connexion
├── connexion-mot-de-passe.html     # 01b · Connexion — mot de passe
├── inscription.html                # (pas dans la maquette) Demander l'accès
├── fil.html                        # 02 · Fil — ENSISA 1A IR
├── sujet.html                      # 03 · Sujet
├── admin-tableau-de-bord.html      # 04 · Admin — Tableau de bord
├── admin-utilisateurs.html         # 05 · Admin — Utilisateurs
├── admin-signalements.html         # 06 · Admin — Signalements
└── assets/
    ├── css/
    │   ├── style.css               # point d'entrée : importe tout le reste
    │   ├── tokens.css              # couleurs, polices, espacements, thème sombre
    │   ├── icons.svg               # sprite : toutes les icônes en un fichier
    │   └── components/             # un fichier par famille de composants
    └── js/
        └── script.js               # tout le JavaScript (classes)
```

Le thème visuel s'appelle **« Cahier de cours »** : tout imite un cahier
d'écolier. La marge de gauche a un trait rouge, les étiquettes sont des
**surligneurs**, les statuts des **tampons**, les remarques sont écrites **au
stylo** (police manuscrite Caveat), les encadrés sont des **post-it** et les
chiffres clés des **fiches bristol**. Les noms des classes CSS reprennent ce
vocabulaire (`.surligneur`, `.tampon`, `.postit`, `.fiche`, `.marge`…). On
retrouve ainsi facilement dans le code un élément vu dans Figma.

Les pages sont **statiques** : les données (sujets, utilisateurs…) sont écrites
en dur. Elles servent de modèle pour les templates Django. Les commentaires
`<!-- … -->` et `// Django : …` indiquent ce que le serveur remplacera.

> Le vocabulaire du forum correspond à celui du sujet « chat » de l'énoncé :
> un **espace** (ENSISA · 1A IR…) est un **salon**, un **sujet** est un fil de
> discussion et les **réponses** sont les messages. Le JavaScript rafraîchit
> ces messages sans recharger la page (voir §4).

---

## 2. Principes communs à toutes les pages

### 2.1 Le squelette HTML

Toutes les pages commencent de la même façon :

```html
<!doctype html>
<html lang="fr">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>… · Agora</title>
    <link rel="stylesheet" href="assets/css/style.css" />
    <script src="assets/js/script.js" defer></script>
  </head>
```

- `lang="fr"` : les lecteurs d'écran prononcent le texte en français.
- `viewport` : sans cette balise, un téléphone afficherait la page « en
  miniature » au lieu d'appliquer les règles mobiles.
- **Un seul** fichier CSS et **un seul** fichier JS pour tout le site.
- `defer` : le script est téléchargé en parallèle mais exécuté **après** la
  lecture du HTML. Il trouve donc tous les éléments, sans attendre
  `DOMContentLoaded`.

### 2.2 Les deux gabarits

Il y a deux familles de pages.

**Gabarit « entrée »** (connexion, mot de passe, inscription) : deux colonnes.

```html
<main class="entree">
  <section class="entree__couverture">…étiquette du cahier…</section>
  <section class="entree__feuille">…formulaire…</section>
</main>
```

**Gabarit « application »** (fil, sujet, pages admin) :

```html
<div class="app">
  <nav class="marge" id="menu" popover>…</nav>      <!-- colonne de gauche -->
  <div class="app__principal">
    <header class="barre-haut">…</header>         <!-- bureau -->
    <header class="barre-mobile">…</header>       <!-- mobile -->
    <main class="page" id="contenu">
      <div class="page__colonne">…</div>          <!-- contenu principal -->
      <aside class="page__cote">…</aside>          <!-- colonne de droite -->
    </main>
    <nav class="onglets-mobile">…</nav>           <!-- mobile : barre du bas -->
  </div>
</div>
```

`.app` est une **grille CSS** de deux colonnes (264 px pour la marge, le reste
pour la page), comme dans Figma. Sous 768 px de large, la grille passe à une
seule colonne. La barre du haut « bureau » est alors masquée, et la barre
mobile et les onglets du bas apparaissent.

### 2.3 Le menu mobile sans JavaScript : l'API `popover`

La marge est **à la fois** la colonne de gauche sur ordinateur **et** le tiroir
qui s'ouvre sur téléphone. On utilise l'attribut HTML natif `popover` :

```html
<button popovertarget="menu">☰</button>
<nav class="marge" id="menu" popover>…</nav>
```

- Le navigateur gère seul l'ouverture, la fermeture (clic à l'extérieur, touche
  Échap) et le placement au-dessus du reste.
- Sur ordinateur, le CSS force la marge à rester visible
  (`.marge[popover] { display: flex; position: sticky; … }`).
- Sur mobile, elle redevient un tiroir fixé à gauche, masqué tant qu'il n'est
  pas ouvert (`:not(:popover-open) { display: none }`).

On n'a besoin d'aucune ligne de JS pour ouvrir ou fermer le menu. Le script
ajoute seulement un confort : fermer le tiroir quand on clique sur un lien.

### 2.4 Accessibilité (navigation sans souris)

L'énoncé cite l'« accessibilité sans souris ». Voici ce qui a été fait :

| Technique | Où | Pourquoi |
|---|---|---|
| Lien d'évitement `.evitement` | 1er élément de chaque page | `Tab` → « Aller au contenu » saute la navigation |
| Vrais `<button>` pour les actions, `<a>` pour la navigation | partout | utilisables au clavier (Entrée / Espace) sans JS en plus |
| `aria-current="page"` | lien actif de la marge, onglet mobile actif | le lecteur d'écran annonce « page actuelle » ; le CSS s'en sert aussi pour le style |
| `role="tablist"` / `role="tab"` + `aria-selected` | onglets Récents / Populaires… | annoncés comme des onglets, flèches ←/→ gérées en JS |
| `aria-pressed` | boutons de vote, « Suivre », thème | boutons bascule : l'état est annoncé |
| `aria-label` | boutons qui ne sont qu'une icône | sinon le bouton n'aurait pas de nom |
| `aria-hidden="true"` sur les icônes et avatars décoratifs | partout | évite que le lecteur lise « LM » ou rien |
| `<label for>` sur chaque champ | formulaires | cliquer le libellé met le curseur dans le champ, le lecteur lit le libellé |
| `aria-describedby` | champs avec aide | l'aide est lue avec le champ |
| `aria-invalid` + `role="alert"` | formulaires d'entrée | erreur annoncée, champ en rouge (CSS) |
| `<dialog>` + `showModal()` | Écrire un sujet, Signaler | le navigateur piège le focus dans la boîte et gère Échap |
| `<details>` / `<summary>` | FAQ | accordéon natif, fonctionne sans JS |
| `:focus-visible` | `tokens.css` | contour visible au clavier seulement |
| `role="status"` | annonces temporaires | « Réponse publiée » est lu à voix haute |

### 2.5 Les icônes : un sprite SVG

Plutôt que 28 fichiers ou du SVG recopié partout, toutes les icônes sont des
`<symbol>` dans **un seul** fichier `assets/css/icons.svg`. On en affiche une
avec `<use>` :

```html
<svg class="icon icon--18" aria-hidden="true">
  <use href="assets/css/icons.svg#arrow-up"></use>
</svg>
```

Le trait des icônes utilise `stroke: currentColor` : une icône prend la
couleur du texte qui l'entoure, y compris en mode sombre. Les tailles viennent
des classes `icon--14/16/18/22/24`.

⚠ Un sprite externe ne s'affiche pas si on ouvre le fichier en double-cliquant
(`file://`). Il faut un petit serveur, voir §6.

### 2.6 Le mode jour / nuit

Toutes les couleurs sont des **variables CSS** définies dans `tokens.css`. Le
thème sombre redéfinit simplement ces variables :

```css
:root { --ink: #1f2944; … }                  /* jour */
:root[data-theme="dark"] { --ink: #eee7d7; … } /* nuit */
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { … } }
```

- Sans choix de l'utilisateur, on suit le réglage du système.
- Le bouton « ☾ nuit / ☀ jour » (`[data-bascule-theme]`) écrit `data-theme`
  sur `<html>` et retient le choix dans `localStorage`.

---

## 3. Le CSS : organisation et conventions

`style.css` ne contient que des `@import`, dans cet ordre :

| Fichier | Contenu |
|---|---|
| `tokens.css` | variables (couleurs jour/nuit, polices Google Fonts, espacements, rayons, ombres), classes typographiques `.t-hero`, `.t-display`, `.t-note`…, focus |
| `components/base.css` | remise à zéro, `.icon`, `.code`, `.sr-only`, `.rot`, `.separateur` |
| `components/buttons.css` | `.btn` + variantes `--encre`, `--crayon`, `--lien`, `--rouge`, `--block` |
| `components/marques.css` | `.surligneur`, `.tampon`, `.avatar`, `.note` |
| `components/formulaires.css` | `.champ`, `.case`, `.interrupteur`, `.methode` |
| `components/navigation.css` | `.nav-item`, `.marge`, `.barre-haut`, `.recherche`, `.intercalaire`, `.barre-mobile`, `.onglets-mobile` |
| `components/contenu.css` | `.sujet`, `.reponse`, `.postit`, `.fiche`, `.vote`, `.question`, `.dialogue`… |
| `components/admin.css` | `.registre` (tableau), `.personne`, `.signalement`, `.identite`, `.barre` (graphique)… |
| `components/accueil.css` | sections de la page d'accueil, `.faq`, `.etiquette` |
| `components/connexion.css` | gabarit `.entree`, `.formulaire` |
| `components/layout.css` | `.app`, `.page`, `.entete`, lien d'évitement, bouton de thème, annonces |

**Un fichier par composant Figma** : chaque composant de la page « Design
system » de Figma (Bouton, Surligneur, Tampon, Marge, Sujet, Réponse…) a son
bloc CSS. Le commentaire au-dessus du bloc rappelle le nom Figma, ses
variantes et un exemple de HTML.

**Nommage de type BEM, en français** :
- `bloc` : `.sujet`
- `bloc__element` : `.sujet__titre`, `.sujet__votes`
- `bloc--variante` : `.btn--encre`, `.tampon--vert`, `.reponse--meilleure`

**L'état passe par les attributs ARIA, pas par des classes** : le lien actif
est stylé avec `[aria-current="page"]`, le vote actif avec
`[aria-pressed="true"]`, l'onglet choisi avec `[aria-selected="true"]`. Le JS
n'a qu'**un** attribut à changer, et le style suit en restant cohérent avec ce
qu'entend un utilisateur de lecteur d'écran.

**Les éléments « de travers »** (post-it, fiches, étiquette) utilisent la classe
`.rot` et une variable :

```html
<aside class="postit postit--jaune rot" style="--rot: -4deg">
```

`.rot { transform: rotate(var(--rot, 0deg)); }` : chaque élément a son propre
angle, recopié de Figma, sans créer une classe par angle.

**Graphique en pur CSS** (tableau de bord) : la longueur des barres est
calculée par le CSS à partir de deux variables posées dans le HTML :

```html
<li class="barre" style="--valeur: 54; --max: 82">
```
```css
.barre__trait { width: calc(var(--valeur) / var(--max) * 65%); }
```

Avec Django, il suffira d'écrire `style="--valeur: {{ e.nb_sujets }}; --max: {{ max }}"`.

**Responsive** : deux points de rupture principaux, `1100px` (les colonnes
côte à côte passent l'une sous l'autre) et `767px` (passage au gabarit mobile).
Le tableau des utilisateurs défile horizontalement sur mobile
(`.registre-defile { overflow-x: auto }`).

---

## 4. Le JavaScript : `script.js`

Le script est écrit en **JavaScript natif** (pas de jQuery : il n'était pas
nécessaire, et l'énoncé l'autorise sans l'imposer). Il respecte la consigne
« pensez objet » : **une classe par fonctionnalité**.

| Classe | Rôle | Pages |
|---|---|---|
| `Outils` | fonctions utilitaires statiques : `tous()`, `creer()`, `icone()`, `initiales()` | toutes |
| `Annonce` | petit message temporaire en bas de l'écran (`role="status"`) | toutes |
| `GestionTheme` | bascule jour/nuit + `localStorage` | toutes |
| `Votes` | flèches de vote et bouton « 12 · utile » (score ±1, `aria-pressed`) | fil, sujet |
| `Suivre` | bouton « Suivre / Suivi ✓ » | sujet |
| `Dialogues` | ouvre/ferme les `<dialog>` via `data-ouvre-dialogue` / `data-ferme-dialogue` | fil, sujet |
| `FilSujets` | onglets Récents / Populaires / Sans réponse / Épinglés, recherche, publication d'un nouveau sujet | fil |
| `FilReponses` | ajout d'une réponse, compteur, **rafraîchissement périodique** (`fetch`) | sujet |
| `FormulaireSignalement` | envoi du dialogue « Signaler » | sujet |
| `FormulaireEntree` | vérifications avant envoi (domaine `@uha.fr`, mots de passe identiques…) | connexion, inscription |
| `FiltreRegistre` | recherche + onglets dans le tableau des utilisateurs | admin utilisateurs |
| `Moderation` | sélection d'un signalement, boutons de décision | admin signalements |
| `Application` | point de départ : instancie seulement les classes utiles à la page | toutes |

Trois idées à retenir pour l'oral :

1. **Le JS repère les éléments par des attributs `data-*`**
   (`data-liste-sujets`, `data-ouvre-dialogue`…) et **jamais par les classes
   CSS**. On peut donc changer le style sans casser le script, et on voit dans
   le HTML quels éléments sont « branchés ».
2. **Délégation d'évènements** : `Votes` et `Dialogues` mettent **un seul**
   écouteur sur `document` et regardent sur quoi on a cliqué
   (`evenement.target.closest('.vote')`). Les réponses ajoutées plus tard par
   le script fonctionnent donc aussi, sans rebrancher d'écouteur.
3. **Pas d'injection HTML** : le texte tapé par l'utilisateur est inséré avec
   `textContent` (via `Outils.creer`), jamais avec `innerHTML`. Si quelqu'un
   écrit `<script>…`, ce texte s'affiche tel quel au lieu de s'exécuter.
   (Django échappe aussi le HTML dans les templates : la protection est en
   double.)

**Le « rafraîchissement de la fenêtre de chat »** demandé par l'énoncé est
préparé dans `FilReponses` :

```js
if (this.urlApi) {
	window.setInterval(() => this.rafraichir(), FilReponses.INTERVALLE_MS); // 5 s
}
async rafraichir() {
	const reponse = await fetch(`${this.urlApi}?depuis=${this.dernierId}`);
	const donnees = await reponse.json();
	donnees.reponses.forEach((r) => this.ajouter(r));
}
```

En statique, l'attribut `data-url-api` n'existe pas : le rafraîchissement
reste éteint. Le template Django n'aura qu'à l'ajouter
(`<div data-liste-reponses data-url-api="{% url … %}" data-dernier-id="…">`).
La vue côté serveur est décrite dans
[`docs/backend/04-forum-et-api.md`](backend/04-forum-et-api.md).

---

## 5. Les pages, une par une

### 5.1 `index.html` · Accueil public

**Maquette** : page « Cahier · Accueil », frame « 00 · Accueil ».
**Rôle** : présenter Agora aux visiteurs non connectés et les envoyer vers la
connexion ou la demande d'accès.

**Structure** :

```text
header.site-nav          logo · liens d'ancre · bouton thème · Se connecter · Demander l'accès
main#contenu
├── section.hero         accroche + aperçu du forum (feuille + post-it « Règle n° 1 »)
├── section#comment-ca-marche.section--papier   3 fiches bristol numérotées
├── section#pourquoi-ferme.deux-colonnes        texte + 4 « atouts » (icône ronde + titre + texte)
├── section#ecoles.ecoles                        bandeau bleu marine + post-it « Prendre contact »
└── section#faq.faq-section                      4 <details class="faq">
footer.pied              signature · liens · ©
```

**Points de construction** :

- **Navigation** : les liens du menu sont des **ancres** (`href="#faq"`) qui
  font défiler vers la section. Sur mobile, ils passent dans un menu déroulant
  qui utilise lui aussi `popover` (`#menu-accueil`). Le bouton « Demander
  l'accès » est masqué sur mobile pour garder la barre lisible.
- **Titre principal** : `<h1 class="t-hero">` avec `<em>` sur « toute la
  promo ». Le CSS remplace l'italique par la couleur stylo bleue
  (`.hero__titre em { font-style: normal; color: var(--pen) }`). `<em>` garde
  le sens d'une mise en valeur, ce que ne ferait pas un simple `<span>`.
- **Aperçu du forum** (`.hero__visuel`) : on réutilise les **vrais
  composants** `.sujet`, `.intercalaire`, `.surligneur`, `.tampon` du forum,
  sans les recopier en image. Le bloc entier a `aria-hidden="true"` : c'est
  une illustration, un lecteur d'écran n'a pas à lire de faux sujets.
- **Les 3 étapes** : une liste ordonnée `<ol>` (l'ordre a un sens), chaque
  étape est une `.fiche` légèrement tournée (`--rot: 1deg`, `-0.8deg`,
  `0.6deg`).
- **Atouts** : liste `<ul>` d'`.atout` (pastille jaune avec icône + titre
  `<h3>` + texte).
- **FAQ** : `<details>`/`<summary>` natifs. La première question a l'attribut
  `open`. Le « + » devient « − » en CSS seulement
  (`.faq[open] .faq__plus { display: none }`).
- **Hiérarchie des titres** : un seul `<h1>`, un `<h2>` par section, des `<h3>`
  dedans.

**Avec Django** : page publique, template `accueil.html` sans données
dynamiques. Les liens deviennent `{% url 'comptes:connexion' %}` et
`{% url 'comptes:inscription' %}`. Un utilisateur déjà connecté peut être
redirigé directement vers son fil.

---

### 5.2 `connexion.html` · Choix de la méthode de connexion

**Maquette** : « 01 · Connexion ».
**Rôle** : choisir comment se connecter.

**Structure** :

```text
main.entree
├── section.entree__couverture   fond bleu marine + .etiquette (Agora / École / Classe / Année) + accroche
└── section.entree__feuille
    └── div.formulaire           « bonjour ! » · h1 Connexion · 5 .methode · séparateur « ou » · astuce · post-it
```

**Points de construction** :

- **L'étiquette** de cahier est une carte blanche avec bordure, ombre portée
  décalée et rotation de 2°. Chaque ligne « clé : valeur » est un
  `.etiquette__ligne` avec un pointillé bleu dessous, comme les lignes d'un
  cahier.
- **« bonjour ! »** est décoratif, d'où `aria-hidden="true"` : le vrai titre
  pour les lecteurs d'écran est le `<h1>` « Connexion ».
- **Les méthodes** (`.methode`) sont des **liens** `<a>` et non des boutons :
  chaque méthode mène à une autre adresse (CAS, Microsoft, mot de passe…).
  La méthode recommandée a la variante `.methode--avant` (fond jaune + ombre).
  Au survol, la carte se soulève (`transform: translate(-1px, -1px)` +
  ombre plus forte).
- **Séparateur « ou »** : `.separateur`, deux traits dessinés en `::before` et
  `::after` autour du mot.
- **Post-it** « Pas encore de compte ? » avec un bouton vers
  `inscription.html`.
- Sur mobile (≤ 1000 px), la couverture devient un bandeau en haut, sans les
  lignes de l'étiquette.

**Avec Django** : seule « E-mail et mot de passe » sera réellement
implémentée (`connexion-mot-de-passe.html`). Les méthodes CAS, Microsoft,
clé d'accès et lien magique demandent des bibliothèques externes, interdites
par l'énoncé. On peut les laisser affichées comme « bientôt » (ou les
retirer) et l'expliquer dans le rapport.

---

### 5.3 `connexion-mot-de-passe.html` · Connexion par mot de passe

**Maquette** : « 01b · Connexion — mot de passe ».
**Rôle** : le vrai formulaire de connexion.

**Structure** : même couverture que la page précédente. À droite, un
`<form class="formulaire formulaire--large" novalidate data-formulaire-connexion>` :

```text
lien ← Autres façons de te connecter
h1 Avec un mot de passe + sous-titre
p.formulaire__erreur[role=alert][hidden]      ← message d'erreur (caché au départ)
.champ  Adresse universitaire (type=email, autocomplete=email, aide)
.champ  Mot de passe (type=password, autocomplete=current-password)
button.btn--encre.btn--block  Entrer dans le cahier
lien  Mot de passe oublié ?
post-it  Pas encore de compte ?
```

**Points de construction** :

- **Champ « sur la ligne »** (`.champ__saisie`) : pas de cadre, seulement un
  trait en bas, comme une ligne de cahier. Le trait devient bleu au focus et
  rouge si `aria-invalid="true"`.
- **`autocomplete`** : permet au gestionnaire de mots de passe du navigateur
  de remplir le formulaire.
- **`novalidate`** : on désactive les bulles d'erreur du navigateur pour
  afficher **nos** messages, en français et dans le style du site. C'est
  `FormulaireEntree` qui vérifie :
  - l'adresse se termine par `@uha.fr` ;
  - le mot de passe n'est pas vide.

  En cas d'erreur : envoi bloqué (`preventDefault`), message dans le bandeau
  `role="alert"`, champ fautif en `aria-invalid` et focus dessus.
- En statique, `action="fil.html"` : un envoi valide mène au fil.

**Avec Django** : `<form method="post" action="{% url 'comptes:connexion' %}">`
+ `{% csrf_token %}`. La vérification JS n'est qu'un **confort** : la vraie
vérification est faite par le formulaire Django (voir
[`03-comptes-et-droits.md`](backend/03-comptes-et-droits.md)). Les erreurs
du serveur s'affichent dans le même `p.formulaire__erreur`.

---

### 5.4 `inscription.html` · Demander l'accès

**Maquette** : **absente** de Figma. Cette page a été ajoutée parce que le
cahier des charges exige l'**inscription**. Elle n'utilise que des
composants existants (étiquette, champs, case à cocher, post-it), ce qui la
rend cohérente avec le reste.

**Structure** : couverture + formulaire `data-formulaire-inscription` :
prénom / nom côte à côte (`.formulaire__ligne`, grille 2 colonnes), adresse
universitaire, espace demandé (`<select class="champ__saisie">` stylé comme un
champ ligne, avec une flèche dessinée en SVG dans le `background`), mot de
passe + confirmation, case « J'accepte les règles de la classe ».

**Vérifications JS** (`FormulaireEntree` avec `inscription = true`) :
domaine `@uha.fr`, prénom et nom remplis, mot de passe ≥ 8 caractères, mots
de passe identiques, case cochée.

**Avec Django** : la demande crée un utilisateur **inactif**
(`statut = EN_ATTENTE`). Il apparaît dans « Inscriptions à valider » du
tableau de bord admin, et l'admin le valide. Voir
[`03-comptes-et-droits.md`](backend/03-comptes-et-droits.md).

---

### 5.5 `fil.html` · Fil d'un espace (le « salon »)

**Maquette** : « 02 · Fil — ENSISA 1A IR » (+ « M1 » en mobile).
**Rôle** : la page principale. Elle liste les sujets d'un espace.

**Structure** (gabarit application) :

```text
nav.marge#menu[popover]       logo · Accueil · Notifications(3) · « Mes espaces » · « Cours » · moi
header.barre-haut             recherche · thème · cloche · avatar
header.barre-mobile           ☰ · Agora · thème · cloche · avatar
main.page#contenu
├── .page__colonne
│   ├── .entete               date manuscrite · h1 ENSISA · 1A IR · sous-titre · bouton « Écrire un sujet »
│   └── .onglets-et-liste
│       ├── .intercalaires[role=tablist]   4 onglets <button role=tab>
│       └── .liste-sujets
│           ├── .ecrire                     avatar + faux champ qui ouvre le dialogue
│           ├── div[data-liste-sujets]      4 × article.sujet
│           └── p[data-liste-vide][hidden]  « rien par ici… »
└── aside.page__cote          post-it « Règles de la classe » · « Actifs cette semaine » · « À propos »
nav.onglets-mobile            Fil · Espaces · Écrire · Alertes · Moi
dialog#dialogue-sujet         formulaire « Écrire un sujet »
```

**Le composant `.sujet`** est une **grille CSS à zones nommées** :

```css
grid-template-columns: 56px auto 1fr auto;
grid-template-areas:
  'votes tags    auteur  statut'
  'votes titre   titre   titre'
  'votes extrait extrait extrait'
  'votes pied    pied    pied';
```

La colonne de gauche (56 px) contient la flèche de vote et le score. Elle
correspond à la **marge du cahier**. En mobile, une autre
`grid-template-areas` place les votes en bas, à côté du nombre de réponses
(comme dans la maquette mobile), **sans changer le HTML**.

Chaque sujet porte ses données en attributs :

```html
<article class="sujet" data-score="12" data-reponses="8" data-epingle="false">
```

**Interactions** (`FilSujets`, `Votes`, `Dialogues`) :

- **Onglets** : *Récents* = épinglés d'abord puis ordre du serveur ;
  *Populaires* = tri par `data-score` ; *Sans réponse* = `data-reponses="0"` ;
  *Épinglés* = `data-epingle="true"`. Le tri déplace les `<article>` dans le
  DOM (`append` d'un élément existant le **déplace**), le filtre utilise
  l'attribut `hidden`. Les flèches ← → passent d'un onglet à l'autre.
- **Recherche** (barre du haut) : filtre en direct sur le texte des sujets.
- **Vote** : la flèche passe en `aria-pressed="true"` (jaune), le score
  augmente de 1. Un second clic annule.
- **Écrire un sujet** : le bouton, le faux champ « Écris ici… » et l'onglet
  mobile « Écrire » ont tous `data-ouvre-dialogue="dialogue-sujet"`. Le
  `<dialog>` s'ouvre avec `showModal()`. À l'envoi, le script construit un
  nouvel `article.sujet` (titre, cours choisi = couleur du surligneur,
  anonyme ou non) et l'insère en tête des sujets non épinglés.

**Avec Django** : la marge liste les **espaces dont l'utilisateur est membre**
(`{% for espace in request.user.espaces.all %}`). Les sujets viennent d'une
boucle `{% for sujet in sujets %}` avec les mêmes `data-*`. Le formulaire du
dialogue passe en `method="post"` vers la vue de création de sujet.

---

### 5.6 `sujet.html` · Un sujet et ses réponses

**Maquette** : « 03 · Sujet ».
**Rôle** : lire une question, ses réponses, voter, répondre, signaler.
C'est la **fenêtre de chat** du projet.

**Structure** :

```text
main.page.page--sujet
├── .page__colonne
│   ├── lien ← Retour à ENSISA · 1A IR
│   ├── article.question
│   │   ├── .question__meta     surligneur cours · tampon Résolu · « il y a 3 h · 214 vues »
│   │   ├── .question__titre    h1 + note rouge « TD 3, exo 3 »
│   │   ├── .question__auteur   avatar + nom + détail
│   │   ├── paragraphes + <pre class="code"><code>…</code></pre>
│   │   └── .question__actions  « ↑ 12 · utile » · Répondre · Suivre · Signaler
│   ├── section : h2 « 3 réponses » + note « triées par utilité »
│   │   └── div[data-liste-reponses]   3 × article.reponse (la 1re en --meilleure)
│   └── form.ta-reponse#ta-reponse     zone de texte · interrupteur anonyme · Publier · mention
└── aside.page__cote   « Dans le même chapitre » · « Participants » · post-it vert « Astuce »
dialog#dialogue-signaler   motifs (boutons radio) + détail facultatif
```

**Points de construction** :

- La question est décalée de 64 px à gauche (`.question { padding-left: 64px }`)
  pour s'aligner sur le contenu des réponses, à droite de la colonne des
  votes.
- **Le code** est dans `<pre><code>` : les espaces et retours à la ligne sont
  conservés, en police à chasse fixe sur fond « papier ».
- **Meilleure réponse** : variante `.reponse--meilleure`, avec un trait vert
  vertical (pseudo-élément `::before`), le tampon « Meilleure réponse » et la
  note « ✓ validée par Lucas ».
- **Réponse anonyme** : avatar « ? » et nom « Étudiant anonyme ». La mention
  sous le formulaire rappelle que l'anonymat ne vaut pas pour les admins.
- **Interrupteur** « publier anonymement » : une case à cocher
  `role="switch"` dessinée en CSS (`appearance: none` + dégradé radial pour la
  pastille). Il reste une vraie case : envoyé dans le formulaire, utilisable
  au clavier.
- **Signaler** : chaque bouton « Signaler » ouvre le même `<dialog>`. Les
  motifs sont un `<fieldset>` de boutons radio avec `<legend>`.

**Interactions** (`FilReponses`, `Votes`, `Suivre`, `FormulaireSignalement`) :

- **Publier la réponse** : le texte est vérifié (non vide, sinon
  `aria-invalid`), puis une `article.reponse` est construite **avec la même
  structure** que les réponses du HTML et ajoutée en bas. Le compteur
  « N réponses » est mis à jour. Les doubles sauts de ligne créent des
  paragraphes.
- **Rafraîchissement** : voir §4. Toutes les 5 s, le script demandera au
  serveur les réponses dont l'`id` est plus grand que la dernière connue.
- « 12 · utile » et « Suivre » sont des boutons bascule (`aria-pressed`).

**Avec Django** : vue `sujet_detail(request, pk)`. La consultation incrémente
le compteur de vues. Le formulaire envoie en `fetch` (POST + jeton CSRF) vers
l'API et ajoute la réponse renvoyée. L'auteur du sujet voit en plus un bouton
« Marquer comme meilleure réponse ».

---

### 5.7 `admin-tableau-de-bord.html`

**Maquette** : « 04 · Admin — Tableau de bord ».
**Rôle** : vue d'ensemble pour les administrateurs.

**Structure** :

```text
nav.marge (variante admin)   « salle des profs ✎ » · Tableau de bord · Utilisateurs · Invitations(4) · Espaces
                             · « Modération » Signalements(5) · Journal d'audit · « Système » Paramètres
                             · ← Retour au forum · moi (administrateur)
header.barre-haut (type Titre)   « Tableau de bord » + note « semaine du 9 nov. »
main.page.page--empilee.page--aere
├── ul.fiches      4 fiches bristol : 412 inscrits · 9 en attente · 5 signalements · 238 sujets
├── .tableau-milieu
│   ├── section Activité par espace   ul.barres (5 barres CSS)
│   └── aside.postit--a-faire         4 cases à cocher manuscrites
└── section Inscriptions à valider    .bloc-entete (titre · tampon · boutons) + table.registre
```

**Points de construction** :

- La **marge admin** réutilise exactement les composants de la marge
  étudiant. Seuls les liens changent. Dans Figma, c'est la variante
  « Espace = Admin » du même composant.
- La page n'a pas de colonne de côté : `.page--empilee` empile les blocs sur
  toute la largeur. Le `<h1>` est en `.sr-only` (lisible par les lecteurs
  d'écran mais invisible), car le titre visible est dans la barre du haut.
- **Fiches** : `<ul class="fiches">` en grille
  `repeat(auto-fit, minmax(200px, 1fr))` : 4 colonnes sur grand écran, moins
  quand la place manque, sans media query. Chaque `.fiche` est tournée
  différemment.
- **Barres** : voir §3 (largeur calculée en CSS). La couleur vient de la
  classe `surligneur--rose`, etc.
- **« À faire aujourd'hui »** : cases `.case--manuscrite`. Une case cochée
  barre le texte en CSS (`input:checked + span { text-decoration: line-through }`).
- **Tableau** : une vraie `<table>` (des données en lignes et colonnes, donc
  la bonne balise), avec `<thead>`/`<th>`. La colonne d'actions a un en-tête
  `<span class="sr-only">Actions</span>`, pour ne pas laisser un en-tête vide.

**Avec Django** : les chiffres viennent de requêtes `count()` et
`annotate()`, voir [`05-moderation.md`](backend/05-moderation.md). « Valider
la sélection » ajoutera une case par ligne et un POST.

---

### 5.8 `admin-utilisateurs.html`

**Maquette** : « 05 · Admin — Utilisateurs ».
**Rôle** : lister, chercher et gérer les comptes.

**Structure** : `.outils` (champ Rechercher + Exporter CSV + Inviter) →
`.intercalaires` (Tous · 412 / En attente · 9 / Modérateurs · 3 / Suspendus · 2)
→ `table.registre#registre-utilisateurs` (7 lignes) → `nav.pagination`.

- **Rôle** = surligneur (Admin jaune, Modératrice bleu, Étudiant papier).
  **Statut** = tampon (Actif vert, En attente bleu, Suspendue rouge).
- Chaque `<tr>` porte `data-statut="actif moderateur"`. `FiltreRegistre`
  filtre les lignes selon l'onglet choisi **et** le texte cherché (nom,
  e-mail, promo…).
- « Précédent » a `aria-disabled="true"` (page 1) : grisé et annoncé comme
  désactivé.

**Avec Django** : filtre et pagination **côté serveur**
(`?q=…&statut=…&page=2`, avec `Paginator`), car 412 utilisateurs ne
tiennent pas sur une page. L'export CSV se fait avec le module `csv` de
Python et une `HttpResponse`, sans bibliothèque.

---

### 5.9 `admin-signalements.html` · Modération

**Maquette** : « 06 · Admin — Signalements ».
**Rôle** : traiter les contenus signalés. C'est la **fonction de modération**
demandée par l'énoncé.

**Structure** :

```text
.intercalaires    Ouverts · 5 / Traités · 128 / Tous
.moderation
├── nav.signalements[data-file-signalements]   5 × a.signalement (le 1er avec aria-current="true")
└── article.detail#signalement-482
    ├── .detail__entete   h2 « Signalement n° 482 » · tampon Ouvert · note rouge
    ├── .detail__meta
    ├── Contenu signalé   blockquote.citation (auteur anonyme, texte, pièce jointe)
    ├── Pourquoi on le signale   3 × li.motif-ligne (qui · motif)
    ├── Identité réelle · admins seulement   .identite (nom réel + « ta consultation est notée… »)
    └── .decision   Retirer le post · Avertir l'auteur · Suspendre 7 jours · Classer sans suite
```

- La file est une `<nav>` de **liens** : avec Django, chaque signalement aura
  sa propre URL (`/moderation/signalements/482/`), donc un lien direct et le
  bouton « retour » du navigateur fonctionnent. En statique, `Moderation`
  empêche la navigation et déplace seulement `aria-current`.
- Le contenu signalé est dans un `<blockquote>` : c'est une citation.
- Le bloc **Identité réelle** montre la règle de la FAQ : *anonyme pour la
  promo, pas pour la modération, et chaque consultation est tracée*. Côté
  Django, afficher ce bloc **crée une entrée dans le journal d'audit**.
- Les boutons de décision affichent une annonce. Avec Django, ce sont des
  POST.

---

## 6. Tester le front-end

Le sprite d'icônes demande un serveur HTTP (pas de `file://`). Depuis la
racine du projet :

```bash
python3 -m http.server 8765 --directory frontend
```

Puis ouvrir <http://localhost:8765/>. Parcours conseillé : Accueil → Se
connecter → E-mail et mot de passe (essayer une adresse `@gmail.com` pour voir
l'erreur, puis `@uha.fr`) → Fil (onglets, vote, « Écrire un sujet ») → un
sujet (répondre, signaler, suivre) → `admin-tableau-de-bord.html` →
Utilisateurs (recherche, onglets) → Signalements (sélection, décisions). Tester
aussi le bouton ☾ et une fenêtre étroite (mobile).

Une fois branché sur Django, c'est `python manage.py runserver` qui servira
les pages et les fichiers statiques.

---

## 7. Correspondance avec le cahier des charges

| Exigence de l'énoncé | Où dans le front-end |
|---|---|
| Inscription | `inscription.html` |
| Connexion | `connexion.html`, `connexion-mot-de-passe.html` |
| Gestion des droits (compte admin) | marge admin, pages `admin-*.html`, rôles dans le registre |
| Fonction de modération | `admin-signalements.html`, dialogue « Signaler » de `sujet.html` |
| Création de salons / plusieurs salons | espaces dans la marge ; page « Espaces » à créer côté admin |
| Rafraîchissement de la fenêtre de chat | `FilReponses.rafraichir()` (`fetch` toutes les 5 s) |
| Mode jour / nuit | `GestionTheme` + variables de `tokens.css` |
| Accessibilité sans souris | §2.4 |
| Profils | marge « moi », avatars, bouton « Voir le profil » (page à créer) |
| JavaScript orienté objet | `script.js`, une classe par fonctionnalité |
| Pas d'autre bibliothèque que jQuery / Bootstrap | aucune bibliothèque : HTML, CSS et JS natifs (+ polices Google Fonts) |
