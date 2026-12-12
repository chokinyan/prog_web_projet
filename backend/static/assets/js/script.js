/**
 * Agora — scripts du front-end.
 *
 * Un seul fichier, chargé avec `defer` sur toutes les pages. Chaque
 * fonctionnalité est une classe qui ne s'active que si les éléments dont elle
 * a besoin existent dans la page (ex. : FilReponses ne fait rien sur la page
 * de connexion). Les éléments sont repérés par des attributs `data-*`, jamais
 * par les classes CSS : on peut changer le style sans casser le script.
 *
 * Aucune bibliothèque : JavaScript natif (ES2020). Les données viennent des
 * gabarits Django ; le script ne parle au serveur que pour les votes et pour
 * rafraîchir les réponses.
 */
'use strict';

/* ==========================================================================
   Utilitaires
   ========================================================================== */

/** Petites fonctions partagées par toutes les classes. */
class Outils {
	static jetonCsrf() {
		const meta = document.querySelector('meta[name="csrf-token"]');
		return meta ? meta.content : '';
	}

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
 * Votes : flèche des sujets et réponses, et bouton « 12 · utile ».
 *
 * Un bouton à voter porte data-voter (son adresse). Le serveur pose ou retire
 * le vote et renvoie le score, que l'on affiche sans recharger la page.
 */
class Votes {
	constructor() {
		document.addEventListener('click', (evenement) => {
			const bouton = evenement.target.closest('[data-voter]');
			if (bouton) {
				this.voter(bouton);
			}
		});
	}

	/** @param {HTMLButtonElement} bouton */
	async voter(bouton) {
<<<<<<< HEAD
		const url = bouton.dataset.urlVote;
		if (!url) {
			return;
		}
		const conteneur = bouton.hasAttribute('data-vote-utile') ? bouton : bouton.parentElement;
		const affichage = conteneur.querySelector('[data-score-affiche]');
		try {
			const reponse = await fetch(url, {
				method: 'POST',
				headers: { 'X-CSRFToken': Outils.jetonCsrf() },
			});
			if (!reponse.ok) return;
			const donnees = await reponse.json();
			affichage.textContent = String(donnees.score);
			bouton.setAttribute('aria-pressed', String(donnees.a_vote));
		} catch (erreur) {
			console.warn('Vote impossible', erreur);
		}
		const article = bouton.closest('[data-score]');
		if (article) {
			article.dataset.score = String(affichage.textContent);
=======
		// Le jeton CSRF vient d'un des formulaires de la page.
		const jeton = document.querySelector('[name="csrfmiddlewaretoken"]').value;
		try {
			const reponse = await fetch(bouton.dataset.voter, {
				method: 'POST',
				headers: { 'X-CSRFToken': jeton, Accept: 'application/json' },
			});
			if (!reponse.ok) {
				throw new Error(`HTTP ${reponse.status}`);
			}
			const donnees = await reponse.json();
			// Le score est dans le bouton (« utile ») ou à côté de la flèche.
			const conteneur = bouton.querySelector('[data-score-affiche]') ? bouton : bouton.parentElement;
			conteneur.querySelector('[data-score-affiche]').textContent = String(donnees.score);
			bouton.setAttribute('aria-pressed', String(donnees.a_vote));
		} catch (erreur) {
			Annonce.afficher('Vote non enregistré. Recharge la page.');
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
		}
	}
}

/* ==========================================================================
   Boîtes de dialogue
   ========================================================================== */

/**
 * Ouvre un <dialog> natif avec showModal() : le navigateur gère le fond
 * grisé, la touche Échap et le piège du focus clavier.
 * - [data-ouvre-dialogue="id"] ouvre le dialogue « id » ; si le bouton porte
 *   data-action, le formulaire du dialogue sera envoyé à cette adresse ;
 * - [data-ferme-dialogue] (dans un dialogue) le ferme ;
 * - <dialog data-ouvre-au-chargement> s'ouvre dès l'arrivée sur la page
 *   (formulaire refusé par le serveur, à corriger).
 */
class Dialogues {
	constructor() {
		document.addEventListener('click', (evenement) => {
			const ouvreur = evenement.target.closest('[data-ouvre-dialogue]');
			if (ouvreur) {
				evenement.preventDefault();
				this.ouvrir(ouvreur.dataset.ouvreDialogue, ouvreur.dataset.action);
				return;
			}
			const fermeur = evenement.target.closest('[data-ferme-dialogue]');
			if (fermeur) {
				fermeur.closest('dialog').close();
			}
		});
		Outils.tous('dialog[data-ouvre-au-chargement]').forEach((d) => this.ouvrir(d.id));
	}

	ouvrir(id, action) {
		const dialogue = document.getElementById(id);
		if (dialogue && action) {
			dialogue.querySelector('form').action = action;
		}
		if (dialogue && !dialogue.open) {
			dialogue.showModal();
		}
	}
}

/* ==========================================================================
<<<<<<< HEAD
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

}

/* ==========================================================================
=======
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
   Page sujet : réponses (envoi + rafraîchissement)
   ========================================================================== */

/**
 * Rafraîchit la liste des réponses d'un sujet : c'est le « chat » du projet.
 *
 * L'envoi est un formulaire ordinaire, traité par Django. Ce script interroge
 * l'adresse data-url-api toutes les 5 s et ajoute les réponses arrivées
 * entre-temps (celles des autres), sans recharger la page.
 */
class FilReponses {
	static INTERVALLE_MS = 5000;

	constructor(liste) {
		this.liste = liste;
		this.compteur = document.querySelector('[data-nb-reponses]');
		this.urlApi = liste.dataset.urlApi || null;
		this.dernierId = Number(liste.dataset.dernierId || 0);
		if (this.urlApi) {
			window.setInterval(() => this.rafraichir(), FilReponses.INTERVALLE_MS);
		}
	}

<<<<<<< HEAD
	async envoyer(evenement, formulaire) {
		evenement.preventDefault();
		const champ = formulaire.querySelector('textarea');
		const texte = champ.value.trim();
		if (!texte) {
			champ.setAttribute('aria-invalid', 'true');
			champ.focus();
			return;
		}
		champ.removeAttribute('aria-invalid');
		try {
			const reponse = await fetch(this.urlApi, {
				method: 'POST',
				body: new FormData(formulaire),
				headers: {
					Accept: 'application/json',
					'X-CSRFToken': Outils.jetonCsrf(),
				},
			});
			if (reponse.status === 201) {
				const r = await reponse.json();
				this.ajouter(r);
				this.dernierId = Math.max(this.dernierId, r.id);
				formulaire.reset();
				Annonce.afficher('Réponse publiée.');
			} else {
				Annonce.afficher('La réponse n\'a pas pu être publiée.');
			}
		} catch (erreur) {
			console.warn('Publication impossible', erreur);
			Annonce.afficher('La réponse n\'a pas pu être publiée.');
		}
	}

=======
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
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
	 * @param {{id?: number, auteur: string, anonyme: boolean, date: string, texte: string, score: number, a_vote: boolean, mienne: boolean, voter: string, signaler: string, modifier: string}} r
	 */
	ajouter(r) {
		// Déjà affichée (ex. : notre propre réponse revenue par le rafraîchissement) ?
		if (r.id && this.liste.querySelector(`[data-id="${r.id}"]`)) {
			return;
		}
		const article = Outils.creer('article', 'reponse');
		if (r.id) {
			article.id = `reponse-${r.id}`;
			article.dataset.id = String(r.id);
		}

		const votes = Outils.creer('div', 'reponse__votes');
		const vote = Outils.creer('button', 'vote');
		vote.type = 'button';
		vote.setAttribute('aria-pressed', String(r.a_vote));
		vote.setAttribute('aria-label', 'Voter pour cette réponse');
		vote.dataset.voter = r.voter;
		vote.disabled = r.mienne; // on ne vote pas pour soi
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
		r.texte.split(/\n{2,}/).forEach((bloc) => {
			const paragraphe = Outils.creer('p', '', bloc);
			paragraphe.style.whiteSpace = 'pre-line'; // garde les retours à la ligne simples
			corps.append(paragraphe);
		});

		const actions = Outils.creer('div', 'reponse__actions');
		const repondre = Outils.creer('a', 'btn btn--lien', 'Répondre');
		repondre.href = '#ta-reponse';
<<<<<<< HEAD
		const signaler = Outils.creer('button', 'btn btn--lien', 'Signaler');
		signaler.type = 'button';
		signaler.dataset.ouvreDialogue = 'dialogue-signaler';
		actions.append(repondre, signaler);
		if (r.peut_supprimer && r.url_suppression) {
			const formulaire = Outils.creer('form');
			formulaire.method = 'post';
			formulaire.action = r.url_suppression;
			const csrf = Outils.creer('input');
			csrf.type = 'hidden';
			csrf.name = 'csrfmiddlewaretoken';
			csrf.value = Outils.jetonCsrf();
			const supprimer = Outils.creer('button', 'btn btn--lien', 'Supprimer la réponse');
			supprimer.type = 'submit';
			formulaire.addEventListener('submit', (evenement) => {
				if (!window.confirm('Supprimer cette réponse ?')) {
					evenement.preventDefault();
				}
			});
			formulaire.append(csrf, supprimer);
			actions.append(formulaire);
=======
		actions.append(repondre);
		if (r.modifier) {
			// Notre réponse : un lien vers la page qui permet de la changer ou de la supprimer.
			const modifier = Outils.creer('a', 'btn btn--lien', 'Modifier');
			modifier.href = r.modifier;
			actions.append(modifier);
		} else {
			const signaler = Outils.creer('button', 'btn btn--lien', 'Signaler');
			signaler.type = 'button';
			signaler.dataset.ouvreDialogue = 'dialogue-signaler';
			signaler.dataset.action = r.signaler;
			actions.append(signaler);
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
		}

		article.append(votes, entete, corps, actions);
		this.liste.append(article);

		if (this.compteur) {
			const nombre = this.liste.children.length;
			this.compteur.textContent = String(nombre);
			document.querySelector('[data-pluriel]').textContent = nombre > 1 ? 's' : '';
		}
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

<<<<<<< HEAD
		if (
			this.inscription &&
			!email.value.trim().toLowerCase().endsWith(FormulaireEntree.DOMAINE)
		) {
=======
		// Les domaines autorisés sont en base : seul le serveur les vérifie.
		if (!email.value.includes('@')) {
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
			champsInvalides.push(email);
			message = 'Indique ton adresse e-mail.';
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
   Confirmation : un bouton portant data-confirmer="question" demande
   « OK / Annuler » avant d'envoyer son formulaire.
   ========================================================================== */

class Confirmation {
	constructor() {
		document.addEventListener('click', (evenement) => {
			const bouton = evenement.target.closest('[data-confirmer]');
			if (bouton && !window.confirm(bouton.dataset.confirmer)) {
				evenement.preventDefault();
			}
		});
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
		new Confirmation();

		const filReponses = document.querySelector('[data-liste-reponses]');
		if (filReponses) {
			new FilReponses(filReponses);
		}
		Outils.tous('[data-formulaire-connexion]').forEach((f) => new FormulaireEntree(f));
		Outils.tous('[data-formulaire-inscription]').forEach((f) => new FormulaireEntree(f, true));

		// Messages envoyés par Django (voir les gabarits).
		Outils.tous('[data-annonce]').forEach((m) => Annonce.afficher(m.textContent));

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
