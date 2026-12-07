/**
 * Agora — scripts du front-end.
 *
 * Un seul fichier, chargé avec `defer` sur toutes les pages. Chaque
 * fonctionnalité est une classe qui ne s'active que si les éléments dont elle
 * a besoin existent dans la page (ex. : FilSujets ne fait rien sur la page de
 * connexion). Les éléments sont repérés par des attributs `data-*`, jamais
 * par les classes CSS : on peut changer le style sans casser le script.
 *
 * Aucune bibliothèque : JavaScript natif (ES2020). Les données affichées
 * sont pour l'instant écrites en dur dans le HTML ; les commentaires
 * « Django : » indiquent où brancher le serveur.
 */
'use strict';

/* ==========================================================================
   Utilitaires
   ========================================================================== */

/** Petites fonctions partagées par toutes les classes. */
class Outils {
	/**
	 * Raccourci pour querySelectorAll qui renvoie un vrai tableau.
	 * @param {string} selecteur
	 * @param {ParentNode} [racine=document]
	 * @returns {Element[]}
	 */
	static tous(selecteur, racine = document) {
		return Array.from(racine.querySelectorAll(selecteur));
	}

	/**
	 * Crée un élément avec des classes et un texte (texte inséré avec
	 * textContent : aucun risque d'injection HTML).
	 * @param {string} balise
	 * @param {string} [classes='']
	 * @param {string} [texte='']
	 * @returns {HTMLElement}
	 */
	static creer(balise, classes = '', texte = '') {
		const element = document.createElement(balise);
		if (classes) {
			element.className = classes;
		}
		if (texte) {
			element.textContent = texte;
		}
		return element;
	}

	/**
	 * Crée une icône du sprite (assets/css/icons.svg).
	 * @param {string} nom - identifiant du symbole (ex. 'arrow-up')
	 * @param {string} [taille=''] - '14', '16', '18', '22' ou '24'
	 * @returns {SVGSVGElement}
	 */
	static icone(nom, taille = '') {
		const ns = 'http://www.w3.org/2000/svg';
		const svg = document.createElementNS(ns, 'svg');
		svg.setAttribute('class', taille ? `icon icon--${taille}` : 'icon');
		svg.setAttribute('aria-hidden', 'true');
		const use = document.createElementNS(ns, 'use');
		use.setAttribute('href', `${Outils.cheminSprite()}#${nom}`);
		svg.append(use);
		return svg;
	}

	/**
	 * Chemin du sprite d'icônes, lu sur une icône déjà présente dans la page.
	 * Ainsi le script marche tel quel en statique (assets/css/icons.svg) comme
	 * avec Django ({% static 'css/icons.svg' %} → /static/css/icons.svg).
	 * @returns {string}
	 */
	static cheminSprite() {
		const use = document.querySelector('svg use[href*="#"]');
		return use ? use.getAttribute('href').split('#')[0] : 'assets/css/icons.svg';
	}

	/**
	 * Initiales à partir d'un nom : « Lucas Martin » → « LM ».
	 * @param {string} nom
	 * @returns {string}
	 */
	static initiales(nom) {
		return nom
			.split(/\s+/)
			.filter(Boolean)
			.slice(0, 2)
			.map((mot) => mot[0].toUpperCase())
			.join('');
	}
}

/**
 * Petit message temporaire en bas de l'écran (« Signalement envoyé », …).
 * Le conteneur a role="status" : les lecteurs d'écran annoncent le message.
 */
class Annonce {
	static afficher(message) {
		let zone = document.querySelector('[data-annonces]');
		if (!zone) {
			zone = Outils.creer('div', 'annonces');
			zone.setAttribute('role', 'status');
			zone.dataset.annonces = '';
			document.body.append(zone);
		}
		const bulle = Outils.creer('p', 'annonce', message);
		zone.append(bulle);
		window.setTimeout(() => bulle.remove(), 3500);
	}
}

/* ==========================================================================
   Thème jour / nuit
   ========================================================================== */

/**
 * Bascule entre le thème clair et le thème sombre.
 * Le choix est stocké dans localStorage et appliqué via l'attribut
 * data-theme de <html> (les couleurs sont dans tokens.css).
 * Sans choix enregistré, on suit le réglage du système.
 */
class GestionTheme {
	static CLE = 'agora-theme';

	constructor() {
		this.racine = document.documentElement;
		this.boutons = Outils.tous('[data-bascule-theme]');
		this.systemeSombre = window.matchMedia('(prefers-color-scheme: dark)');

		const memorise = localStorage.getItem(GestionTheme.CLE);
		if (memorise) {
			this.racine.dataset.theme = memorise;
		}
		this.boutons.forEach((bouton) => {
			bouton.addEventListener('click', () => this.basculer());
		});
		this.majBoutons();
	}

	/** @returns {'light'|'dark'} le thème réellement affiché */
	get themeActuel() {
		if (this.racine.dataset.theme) {
			return this.racine.dataset.theme;
		}
		return this.systemeSombre.matches ? 'dark' : 'light';
	}

	basculer() {
		const suivant = this.themeActuel === 'dark' ? 'light' : 'dark';
		this.racine.dataset.theme = suivant;
		localStorage.setItem(GestionTheme.CLE, suivant);
		this.majBoutons();
	}

	/** Le bouton propose toujours l'autre thème. */
	majBoutons() {
		const sombre = this.themeActuel === 'dark';
		this.boutons.forEach((bouton) => {
			const court = bouton.hasAttribute('aria-label');
			bouton.textContent = sombre ? (court ? '☀' : '☀ jour') : court ? '☾' : '☾ nuit';
			bouton.setAttribute('aria-pressed', String(sombre));
			bouton.title = sombre ? 'Passer en mode jour' : 'Passer en mode nuit';
		});
	}
}

/* ==========================================================================
   Votes et boutons bascule
   ========================================================================== */

/**
 * Votes : flèche des sujets/réponses (.vote) et bouton « 12 · utile ».
 * Un clic ajoute ou retire une voix ; aria-pressed garde l'état.
 * Délégation d'évènements : un seul écouteur sur document, ce qui marche
 * aussi pour les sujets et réponses ajoutés plus tard par le script.
 *
 * Django : envoyer un POST /api/votes/ (avec le jeton CSRF) et afficher le
 * score renvoyé par le serveur au lieu de le calculer ici.
 */
class Votes {
	constructor() {
		document.addEventListener('click', (evenement) => {
			const bouton = evenement.target.closest('.vote, [data-vote-utile]');
			if (bouton) {
				this.voter(bouton);
			}
		});
	}

	/** @param {HTMLButtonElement} bouton */
	voter(bouton) {
		const conteneur = bouton.hasAttribute('data-vote-utile') ? bouton : bouton.parentElement;
		const affichage = conteneur.querySelector('[data-score-affiche]');
		const dejaVote = bouton.getAttribute('aria-pressed') === 'true';
		const score = Number(affichage.textContent) + (dejaVote ? -1 : 1);

		affichage.textContent = String(score);
		bouton.setAttribute('aria-pressed', String(!dejaVote));

		// Le tri « Populaires » du fil lit data-score sur l'article.
		const article = bouton.closest('[data-score]');
		if (article) {
			article.dataset.score = String(score);
		}
	}
}

/** Bouton « Suivre » d'un sujet. */
class Suivre {
	constructor(bouton) {
		this.bouton = bouton;
		bouton.addEventListener('click', () => this.basculer());
	}

	basculer() {
		const suivi = this.bouton.getAttribute('aria-pressed') !== 'true';
		this.bouton.setAttribute('aria-pressed', String(suivi));
		this.bouton.textContent = suivi ? 'Suivi ✓' : 'Suivre';
		Annonce.afficher(suivi ? 'Tu suis ce sujet.' : 'Tu ne suis plus ce sujet.');
	}
}

/* ==========================================================================
   Boîtes de dialogue
   ========================================================================== */

/**
 * Ouvre un <dialog> natif avec showModal() : le navigateur gère le fond
 * grisé, la touche Échap et le piège du focus clavier.
 * - [data-ouvre-dialogue="id"] ouvre le dialogue « id » ;
 * - [data-ferme-dialogue] (dans un dialogue) le ferme.
 */
class Dialogues {
	constructor() {
		document.addEventListener('click', (evenement) => {
			const ouvreur = evenement.target.closest('[data-ouvre-dialogue]');
			if (ouvreur) {
				evenement.preventDefault();
				this.ouvrir(ouvreur.dataset.ouvreDialogue);
				return;
			}
			const fermeur = evenement.target.closest('[data-ferme-dialogue]');
			if (fermeur) {
				fermeur.closest('dialog').close();
			}
		});
	}

	ouvrir(id) {
		const dialogue = document.getElementById(id);
		if (dialogue && !dialogue.open) {
			dialogue.showModal();
		}
	}
}

/* ==========================================================================
   Fil de l'espace : onglets, recherche, nouveau sujet
   ========================================================================== */

/**
 * Trie et filtre la liste des sujets sans recharger la page.
 * Chaque <article> porte data-score, data-date, data-reponses, data-epingle.
 *
 * Django : on peut aussi faire le tri côté serveur (?tri=populaires) ;
 * ce script ne sert alors qu'à éviter le rechargement.
 */
class FilSujets {
	constructor(liste) {
		this.liste = liste;
		this.onglets = Outils.tous('[data-filtre]');
		this.recherche = document.querySelector('[data-recherche]');
		this.vide = document.querySelector('[data-liste-vide]');
		this.filtre = 'recents';

		this.onglets.forEach((onglet) => {
			onglet.addEventListener('click', () => this.choisirOnglet(onglet));
		});
		// Flèches gauche/droite entre les onglets (motif « tablist » ARIA).
		this.onglets.forEach((onglet, i) => {
			onglet.addEventListener('keydown', (evenement) => {
				const pas = { ArrowRight: 1, ArrowLeft: -1 }[evenement.key];
				if (pas) {
					const cible = this.onglets[(i + pas + this.onglets.length) % this.onglets.length];
					cible.focus();
					this.choisirOnglet(cible);
				}
			});
		});
		if (this.recherche) {
			this.recherche.addEventListener('input', () => this.appliquer());
			this.recherche.form.addEventListener('submit', (evenement) => evenement.preventDefault());
		}

		// Ordre d'origine = ordre envoyé par le serveur (« Récents »).
		this.sujets.forEach((sujet, i) => {
			sujet.dataset.ordre = String(i);
		});

		const formulaire = document.querySelector('[data-formulaire-sujet]');
		if (formulaire) {
			formulaire.addEventListener('submit', (evenement) => this.publier(evenement, formulaire));
		}
		this.appliquer();
	}

	get sujets() {
		return Outils.tous('article', this.liste);
	}

	choisirOnglet(onglet) {
		this.onglets.forEach((autre) => {
			autre.setAttribute('aria-selected', String(autre === onglet));
			autre.tabIndex = autre === onglet ? 0 : -1;
		});
		this.filtre = onglet.dataset.filtre;
		this.appliquer();
	}

	/** Trie puis masque les sujets qui ne passent pas le filtre. */
	appliquer() {
		const texte = this.recherche ? this.recherche.value.trim().toLowerCase() : '';
		const tries = this.sujets.sort((a, b) => this.comparer(a, b));
		let visibles = 0;

		tries.forEach((sujet) => {
			this.liste.append(sujet); // append déplace l'élément : la liste est réordonnée
			const visible = this.passeFiltre(sujet) && sujet.textContent.toLowerCase().includes(texte);
			sujet.hidden = !visible;
			visibles += visible ? 1 : 0;
		});
		if (this.vide) {
			this.vide.hidden = visibles > 0;
		}
	}

	/**
	 * « Populaires » : score décroissant.
	 * Sinon : sujets épinglés d'abord, puis l'ordre d'origine du serveur.
	 */
	comparer(a, b) {
		if (this.filtre === 'populaires') {
			return Number(b.dataset.score) - Number(a.dataset.score);
		}
		const epingleA = a.dataset.epingle === 'true' ? 0 : 1;
		const epingleB = b.dataset.epingle === 'true' ? 0 : 1;
		return epingleA - epingleB || Number(a.dataset.ordre) - Number(b.dataset.ordre);
	}

	passeFiltre(sujet) {
		switch (this.filtre) {
			case 'sans-reponse':
				return sujet.dataset.reponses === '0';
			case 'epingles':
				return sujet.dataset.epingle === 'true';
			default:
				return true;
		}
	}

	/**
	 * Ajoute le sujet écrit dans le dialogue en tête du fil.
	 * Django : POST du formulaire vers la vue de création, puis le serveur
	 * renvoie le sujet créé (ou redirige vers sa page).
	 */
	publier(evenement, formulaire) {
		if (!formulaire.reportValidity()) {
			evenement.preventDefault();
			return;
		}
		const donnees = new FormData(formulaire);
		const anonyme = donnees.get('anonyme') === 'on';
		const cours = formulaire.querySelector('[name="cours"]');
		const nom = anonyme ? 'Étudiant anonyme' : 'Chokinyan';

		const article = Outils.creer('article', 'sujet');
		Object.assign(article.dataset, {
			score: '0',
			date: new Date().toISOString(),
			reponses: '0',
			epingle: 'false',
			ordre: '-1', // le plus récent passe devant les autres sujets non épinglés
		});

		const votes = Outils.creer('div', 'sujet__votes');
		const vote = Outils.creer('button', 'vote');
		vote.type = 'button';
		vote.setAttribute('aria-pressed', 'false');
		vote.setAttribute('aria-label', 'Voter pour ce sujet');
		vote.append(Outils.icone('arrow-up', '18'));
		const score = Outils.creer('span', 'sujet__score', '0');
		score.dataset.scoreAffiche = '';
		votes.append(vote, score);

		const tags = Outils.creer('div', 'sujet__tags');
		const tag = Outils.creer('span', `surligneur surligneur--${cours.value}`);
		tag.textContent = cours.selectedOptions[0].textContent;
		tags.append(tag);

		const auteur = Outils.creer('div', 'sujet__auteur');
		const avatar = Outils.creer('span', 'avatar avatar--s', anonyme ? '?' : Outils.initiales(nom));
		avatar.setAttribute('aria-hidden', 'true');
		auteur.append(avatar, Outils.creer('span', 'sujet__nom', nom), Outils.creer('span', 'sujet__date', '· à l\'instant'));

		const statut = Outils.creer('div', 'sujet__statut');
		statut.append(Outils.creer('span', 'tampon tampon--rouge', 'Sans réponse'));

		const titre = Outils.creer('h2', 'sujet__titre');
		const lien = Outils.creer('a', '', donnees.get('titre'));
		lien.href = 'sujet.html';
		titre.append(lien);

		const pied = Outils.creer('p', 'sujet__pied');
		pied.append(Outils.icone('message', '16'), ' 0 réponse');

		article.append(votes, tags, auteur, statut, titre, Outils.creer('p', 'sujet__extrait', donnees.get('texte')), pied);
		this.sujets.forEach((sujet) => {
			sujet.dataset.ordre = String(Number(sujet.dataset.ordre) + 1);
		});
		this.liste.prepend(article);
		formulaire.reset();
		this.appliquer();
		Annonce.afficher('Sujet publié dans ENSISA · 1A IR.');
	}
}

/* ==========================================================================
   Page sujet : réponses (envoi + rafraîchissement)
   ========================================================================== */

/**
 * Gère la liste des réponses d'un sujet : c'est le « chat » du projet.
 *
 * - Envoi : le formulaire « Ta réponse » ajoute la réponse en bas.
 * - Rafraîchissement : si la liste porte data-url-api (ajouté par le
 *   template Django), on interroge le serveur toutes les 5 s et on ajoute
 *   les réponses arrivées entre-temps. Sans cet attribut (maquette
 *   statique), le rafraîchissement reste éteint.
 */
class FilReponses {
	static INTERVALLE_MS = 5000;

	constructor(liste) {
		this.liste = liste;
		this.compteur = document.querySelector('[data-nb-reponses]');
		this.urlApi = liste.dataset.urlApi || null;
		this.dernierId = Number(liste.dataset.dernierId || 0);

		const formulaire = document.querySelector('[data-formulaire-reponse]');
		if (formulaire) {
			formulaire.addEventListener('submit', (evenement) => this.envoyer(evenement, formulaire));
		}
		if (this.urlApi) {
			window.setInterval(() => this.rafraichir(), FilReponses.INTERVALLE_MS);
		}
	}

	envoyer(evenement, formulaire) {
		evenement.preventDefault();
		const champ = formulaire.querySelector('textarea');
		const texte = champ.value.trim();
		if (!texte) {
			champ.setAttribute('aria-invalid', 'true');
			champ.focus();
			return;
		}
		champ.removeAttribute('aria-invalid');
		const anonyme = formulaire.querySelector('[name="anonyme"]').checked;

		// Django : remplacer par
		//   fetch(this.urlApi, { method: 'POST', body: new FormData(formulaire),
		//     headers: { 'X-CSRFToken': jeton } })
		// puis ajouter la réponse renvoyée par le serveur.
		this.ajouter({
			auteur: anonyme ? 'Étudiant anonyme' : 'Chokinyan',
			anonyme,
			date: 'à l\'instant',
			texte,
			score: 0,
		});
		formulaire.reset();
		Annonce.afficher('Réponse publiée.');
	}

	/** Interroge le serveur et ajoute les nouvelles réponses. */
	async rafraichir() {
		if (document.hidden) {
			return; // onglet en arrière-plan : on ne charge pas le serveur pour rien
		}
		try {
			const reponse = await fetch(`${this.urlApi}?depuis=${this.dernierId}`, {
				headers: { Accept: 'application/json' },
			});
			if (!reponse.ok) {
				return;
			}
			const donnees = await reponse.json();
			donnees.reponses.forEach((r) => {
				this.ajouter(r);
				this.dernierId = Math.max(this.dernierId, r.id);
			});
		} catch (erreur) {
			// Réseau coupé : on réessaiera au prochain tour.
			console.warn('Rafraîchissement impossible', erreur);
		}
	}

	/**
	 * Construit une <article class="reponse"> (même structure que le HTML).
	 * @param {{id?: number, auteur: string, anonyme: boolean, date: string, texte: string, score: number}} r
	 */
	ajouter(r) {
		// Déjà affichée (ex. : notre propre réponse revenue par le rafraîchissement) ?
		if (r.id && this.liste.querySelector(`[data-id="${r.id}"]`)) {
			return;
		}
		const article = Outils.creer('article', 'reponse');
		if (r.id) {
			article.dataset.id = String(r.id);
		}

		const votes = Outils.creer('div', 'reponse__votes');
		const vote = Outils.creer('button', 'vote');
		vote.type = 'button';
		vote.setAttribute('aria-pressed', 'false');
		vote.setAttribute('aria-label', 'Voter pour cette réponse');
		vote.append(Outils.icone('arrow-up', '18'));
		const score = Outils.creer('span', 'reponse__score', String(r.score));
		score.dataset.scoreAffiche = '';
		votes.append(vote, score);

		const entete = Outils.creer('div', 'reponse__entete');
		const avatar = Outils.creer('span', 'avatar avatar--s', r.anonyme ? '?' : Outils.initiales(r.auteur));
		avatar.setAttribute('aria-hidden', 'true');
		entete.append(avatar, Outils.creer('span', 'reponse__nom', r.auteur), Outils.creer('span', 'reponse__date', `· ${r.date}`));

		// Le texte peut contenir des retours à la ligne : un paragraphe par bloc.
		const corps = Outils.creer('div', 'reponse__texte');
		r.texte.split(/\n{2,}/).forEach((bloc) => corps.append(Outils.creer('p', '', bloc)));

		const actions = Outils.creer('div', 'reponse__actions');
		const repondre = Outils.creer('a', 'btn btn--lien', 'Répondre');
		repondre.href = '#ta-reponse';
		const signaler = Outils.creer('button', 'btn btn--lien', 'Signaler');
		signaler.type = 'button';
		signaler.dataset.ouvreDialogue = 'dialogue-signaler';
		actions.append(repondre, signaler);

		article.append(votes, entete, corps, actions);
		this.liste.append(article);

		if (this.compteur) {
			this.compteur.textContent = String(this.liste.children.length);
		}
	}
}

/** Envoi du dialogue « Signaler ». */
class FormulaireSignalement {
	constructor(formulaire) {
		formulaire.addEventListener('submit', (evenement) => {
			if (!formulaire.reportValidity()) {
				evenement.preventDefault();
				return;
			}
			// Django : POST /api/signalements/ { publication, motif, detail }
			formulaire.reset();
			Annonce.afficher('Merci ! Les modérateurs de l\'espace vont regarder.');
		});
	}
}

/* ==========================================================================
   Formulaires d'entrée : connexion et inscription
   ========================================================================== */

/**
 * Vérifications « confort » avant l'envoi. Elles ne remplacent PAS les
 * vérifications du serveur (Django refait tout, côté formulaire Python).
 */
class FormulaireEntree {
	static DOMAINE = '@uha.fr';

	constructor(formulaire, inscription = false) {
		this.formulaire = formulaire;
		this.inscription = inscription;
		this.erreur = formulaire.querySelector('[data-erreur]');
		formulaire.addEventListener('submit', (evenement) => this.verifier(evenement));
	}

	verifier(evenement) {
		const f = this.formulaire;
		const email = f.querySelector('[type="email"]');
		const mdp = f.querySelector('[name="password"], [name="password1"]');
		const champsInvalides = [];
		let message = '';

		Outils.tous('[aria-invalid]', f).forEach((champ) => champ.removeAttribute('aria-invalid'));

		if (!email.value.trim().toLowerCase().endsWith(FormulaireEntree.DOMAINE)) {
			champsInvalides.push(email);
			message = `Utilise ton adresse universitaire (${FormulaireEntree.DOMAINE}).`;
		} else if (!mdp.value) {
			champsInvalides.push(mdp);
			message = 'Indique ton mot de passe.';
		} else if (this.inscription) {
			message = this.verifierInscription(champsInvalides);
		}

		if (message) {
			evenement.preventDefault();
			champsInvalides.forEach((champ) => champ.setAttribute('aria-invalid', 'true'));
			this.erreur.textContent = message;
			this.erreur.hidden = false;
			if (champsInvalides[0]) {
				champsInvalides[0].focus();
			}
		}
	}

	/** Règles en plus pour l'inscription. Renvoie un message ou ''. */
	verifierInscription(champsInvalides) {
		const f = this.formulaire;
		const prenom = f.querySelector('[name="first_name"]');
		const nom = f.querySelector('[name="last_name"]');
		const mdp1 = f.querySelector('[name="password1"]');
		const mdp2 = f.querySelector('[name="password2"]');
		const charte = f.querySelector('[name="charte"]');

		if (!prenom.value.trim() || !nom.value.trim()) {
			champsInvalides.push(prenom.value.trim() ? nom : prenom);
			return 'Indique ton prénom et ton nom.';
		}
		if (mdp1.value.length < 8) {
			champsInvalides.push(mdp1);
			return 'Le mot de passe doit faire au moins 8 caractères.';
		}
		if (mdp1.value !== mdp2.value) {
			champsInvalides.push(mdp2);
			return 'Les deux mots de passe ne sont pas identiques.';
		}
		if (!charte.checked) {
			charte.focus();
			return 'Accepte les règles de la classe pour continuer.';
		}
		return '';
	}
}

/* ==========================================================================
   Administration
   ========================================================================== */

/**
 * Registre des utilisateurs : recherche texte + onglets de statut.
 * Chaque <tr> porte data-statut="actif moderateur …".
 * Django : avec beaucoup d'utilisateurs, filtrer côté serveur (?q=&statut=)
 * avec la pagination ; ce script ne filtre que la page affichée.
 */
class FiltreRegistre {
	constructor(table) {
		this.lignes = Outils.tous('tbody tr', table);
		this.recherche = document.querySelector(`[data-filtre-table="${table.id}"]`);
		this.onglets = Outils.tous(`[data-onglets-table="${table.id}"] [role="tab"]`);
		this.statut = '';

		if (this.recherche) {
			this.recherche.addEventListener('input', () => this.appliquer());
		}
		this.onglets.forEach((onglet) => {
			onglet.addEventListener('click', () => {
				this.onglets.forEach((autre) => autre.setAttribute('aria-selected', String(autre === onglet)));
				this.statut = onglet.dataset.statut;
				this.appliquer();
			});
		});
	}

	appliquer() {
		const texte = this.recherche ? this.recherche.value.trim().toLowerCase() : '';
		this.lignes.forEach((ligne) => {
			const statutOk = !this.statut || ligne.dataset.statut.split(' ').includes(this.statut);
			const texteOk = ligne.textContent.toLowerCase().includes(texte);
			ligne.hidden = !(statutOk && texteOk);
		});
	}
}

/**
 * File de modération : sélection d'un signalement et boutons de décision.
 * Django : chaque signalement est un lien vers /admin/signalements/<id>/ ;
 * les décisions sont des POST qui créent aussi une EntreeAudit.
 */
class Moderation {
	constructor(file) {
		this.elements = Outils.tous('[data-signalement]', file);
		this.elements.forEach((element) => {
			element.addEventListener('click', (evenement) => {
				evenement.preventDefault();
				this.selectionner(element);
			});
		});

		Outils.tous('[data-decision-action]').forEach((bouton) => {
			bouton.addEventListener('click', () => this.decider(bouton.dataset.decisionAction));
		});
	}

	selectionner(element) {
		this.elements.forEach((autre) => autre.removeAttribute('aria-current'));
		element.setAttribute('aria-current', 'true');
		const titre = document.getElementById('titre-signalement');
		if (titre) {
			titre.textContent = `Signalement n° ${element.dataset.signalement}`;
		}
	}

	decider(action) {
		const choisi = this.elements.find((e) => e.getAttribute('aria-current') === 'true');
		const numero = choisi ? choisi.dataset.signalement : '?';
		Annonce.afficher(`n° ${numero} : ${action}.`);
	}
}

/* ==========================================================================
   Démarrage : chaque classe ne s'active que si la page en a besoin
   ========================================================================== */

class Application {
	static demarrer() {
		new GestionTheme();
		new Votes();
		new Dialogues();

		const filSujets = document.querySelector('[data-liste-sujets]');
		if (filSujets) {
			new FilSujets(filSujets);
		}
		const filReponses = document.querySelector('[data-liste-reponses]');
		if (filReponses) {
			new FilReponses(filReponses);
		}
		Outils.tous('[data-suivre]').forEach((bouton) => new Suivre(bouton));
		Outils.tous('[data-formulaire-signaler]').forEach((f) => new FormulaireSignalement(f));
		Outils.tous('[data-formulaire-connexion]').forEach((f) => new FormulaireEntree(f));
		Outils.tous('[data-formulaire-inscription]').forEach((f) => new FormulaireEntree(f, true));
		Outils.tous('table.registre[id]').forEach((table) => new FiltreRegistre(table));

		const file = document.querySelector('[data-file-signalements]');
		if (file) {
			new Moderation(file);
		}

		// Sur mobile, fermer le tiroir quand on suit un lien de la marge.
		const menu = document.getElementById('menu');
		if (menu && menu.hidePopover) {
			menu.addEventListener('click', (evenement) => {
				if (evenement.target.closest('a') && menu.matches(':popover-open')) {
					menu.hidePopover();
				}
			});
		}
	}
}

Application.demarrer();
