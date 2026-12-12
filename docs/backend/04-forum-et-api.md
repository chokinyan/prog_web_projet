# 4 · Forum : espaces, sujets, réponses, votes et API JSON

[← 3 · Comptes et droits](03-comptes-et-droits.md) · [Sommaire](README.md) · Suivant : [5 · Modération →](05-moderation.md)

> **État au 10/12** · **fait** : les modèles et les pages statiques. **Reste** : toutes les vues dynamiques et l'API. C'est la plus grosse tâche.
> Détail : [AVANCEMENT.md](../AVANCEMENT.md).

Pages concernées : `fil.html` et `sujet.html`. C'est le cœur du sujet « chat
centralisé » de l'énoncé : un **espace** est un salon, un **sujet** est une
conversation, les **réponses** sont les messages. La fenêtre se
**rafraîchit** sans recharger la page.

## 4.1 Deux façons de parler au serveur

| | Formulaire classique | Requête `fetch` (API JSON) |
|---|---|---|
| Utilisé pour | créer un sujet, signaler, valider la meilleure réponse | voter, publier une réponse, rafraîchir les réponses |
| Le serveur répond | une **redirection** vers une page HTML | du **JSON** |
| La page | se recharge | ne se recharge pas : `script.js` met à jour le DOM |
| Côté Django | `FormView`, `CreateView`… | une `View` qui renvoie `JsonResponse` |

On utilise `fetch` seulement là où recharger la page gênerait. Tout le reste
passe par des formulaires classiques, plus simples et qui marchent sans JS.

## 4.2 Les vues HTML

```python
# forum/views.py
"""Pages du forum : accueil, fil d'un espace, sujet."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, RedirectView

from comptes.permissions import EspaceMixin
from .forms import ReponseForm, SujetForm
from .models import Reponse, Sujet


class AccueilView(LoginRequiredMixin, RedirectView):
    """Après connexion : on envoie l'étudiant dans son premier espace."""

    def get_redirect_url(self, *args, **kwargs):
        espace = self.request.user.espaces.order_by('nom').first()
        return espace.get_absolute_url() if espace else '/'


class FilView(EspaceMixin, ListView):
    """fil.html : les sujets d'un espace, triés selon l'onglet choisi."""

    template_name = 'forum/fil.html'
    context_object_name = 'sujets'
    paginate_by = 20
    TRIS = {'recents', 'populaires', 'sans-reponse', 'epingles'}

    def get_queryset(self):
        sujets = (Sujet.objects.visibles()
                  .filter(espace=self.espace)
                  .select_related('auteur', 'cours')
                  .avec_compteurs())
        tri = self.request.GET.get('tri', 'recents')
        if tri == 'populaires':
            sujets = sujets.order_by('-score', '-cree_le')
        elif tri == 'sans-reponse':
            sujets = sujets.filter(nb_reponses=0)
        elif tri == 'epingles':
            sujets = sujets.filter(epingle=True)
        recherche = self.request.GET.get('q', '').strip()
        if recherche:
            sujets = sujets.filter(Q(titre__icontains=recherche) | Q(contenu__icontains=recherche))
        return sujets

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte.update(espace=self.espace, espace_courant=self.espace,
                        tri=self.request.GET.get('tri', 'recents'),
                        form=SujetForm(espace=self.espace))
        return contexte


class CreerSujetView(EspaceMixin, CreateView):
    """POST du dialogue « Écrire un sujet »."""

    form_class = SujetForm
    http_method_names = ['post']

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['espace'] = self.espace
        return kwargs

    def form_valid(self, form):
        form.instance.espace = self.espace
        form.instance.auteur = self.request.user
        messages.success(self.request, 'Sujet publié.')
        return super().form_valid(form)          # redirige vers sujet.get_absolute_url()

    def form_invalid(self, form):
        messages.error(self.request, 'Le sujet n\'a pas pu être publié : titre et détails sont obligatoires.')
        return redirect(self.espace)


class SujetView(LoginRequiredMixin, DetailView):
    """sujet.html : une question et ses réponses."""

    template_name = 'forum/sujet.html'
    context_object_name = 'sujet'

    def get_queryset(self):
        return Sujet.objects.visibles().select_related('auteur', 'espace', 'cours').avec_score()

    def get_object(self, queryset=None):
        sujet = super().get_object(queryset)
        user = self.request.user
        if not (user.est_admin or user.est_membre(sujet.espace)):
            raise PermissionDenied
        # F() : l'incrément est fait par la base, sans risque si deux personnes ouvrent en même temps
        Sujet.objects.filter(pk=sujet.pk).update(nb_vues=F('nb_vues') + 1)
        return sujet

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        reponses = (self.object.reponses.visibles()
                    .select_related('auteur').avec_score()
                    .order_by('-score', 'cree_le'))          # « triées par utilité »
        contexte.update(reponses=reponses, espace_courant=self.object.espace,
                        form=ReponseForm())
        return contexte


class ValiderReponseView(LoginRequiredMixin, View):
    """POST : l'auteur du sujet coche la meilleure réponse."""

    def post(self, request, pk, reponse_pk):
        sujet = get_object_or_404(Sujet, pk=pk)
        if sujet.auteur != request.user:
            raise PermissionDenied
        sujet.valider(get_object_or_404(Reponse, pk=reponse_pk, sujet=sujet))
        return redirect(sujet)
```

Les **formulaires** :

```python
# forum/forms.py
from django import forms
from .models import Cours, Reponse, Sujet


class SujetForm(forms.ModelForm):
    """Dialogue « Écrire un sujet ». Les cours proposés sont ceux de l'espace."""

    class Meta:
        model = Sujet
        fields = ['titre', 'cours', 'contenu', 'anonyme']

    def __init__(self, *args, espace, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cours'].queryset = Cours.objects.filter(espace=espace)
        if not espace.anonymat_autorise:
            del self.fields['anonyme']


class ReponseForm(forms.ModelForm):
    class Meta:
        model = Reponse
        fields = ['contenu', 'anonyme']
```

> Dans le dialogue du template, renommez `name="texte"` en `name="contenu"`,
> et donnez au `<select name="cours">` la valeur `{{ cours.pk }}`, avec la
> couleur dans un `data-couleur`. Le formulaire passe de `method="dialog"` à
> `method="post" action="{% url 'forum:creer_sujet' slug=espace.slug %}"`.
> `FilSujets.publier()` n'est alors plus utile : retirez l'écouteur
> `submit`, ou gardez-le pour une version `fetch`.

## 4.3 Les onglets : lien ou JavaScript ?

En statique, `FilSujets` trie en JS les 4 sujets présents. Avec une vraie base
paginée, le tri doit se faire **côté serveur** (la page 1 des « Populaires »
n'est pas la page 1 des « Récents » triée autrement). Le plus simple :

```django
<nav class="intercalaires" aria-label="Trier les sujets">
  <a class="intercalaire" href="?tri=recents" {% if tri == 'recents' %}aria-current="page"{% endif %}>Récents</a>
  <a class="intercalaire" href="?tri=populaires" {% if tri == 'populaires' %}aria-current="page"{% endif %}>Populaires</a>
  …
</nav>
```

Le CSS gère déjà `[aria-current="page"]` et `[aria-selected="true"]` pour les
intercalaires. `FilSujets` ne trouve alors plus de `[data-filtre]` et se
contente de la recherche instantanée. La barre de recherche peut aussi
envoyer `?q=` au serveur.

## 4.4 Afficher l'anonymat correctement

**La règle d'or** : le nom réel d'un auteur anonyme ne doit **jamais** sortir
du serveur vers le navigateur d'un étudiant. Il ne doit apparaître ni dans le
HTML, ni dans un attribut, ni dans le JSON. C'est pourquoi le choix du nom se
fait en Python (`publication.nom_affiche_pour(lecteur)`, guide 2), et non en
JS.

Les templates ne peuvent pas appeler une méthode avec un argument. Ajoutez un
petit **filtre de template** :

```python
# forum/templatetags/agora.py
from django import template

register = template.Library()


@register.filter
def nom_pour(publication, lecteur):
    """{{ sujet|nom_pour:user }} → « Lucas M. » ou « Étudiant anonyme »."""
    return publication.nom_affiche_pour(lecteur)


@register.filter
def initiales_pour(publication, lecteur):
    return publication.initiales_pour(lecteur)
```

```django
{% load agora %}
<span class="avatar avatar--s" aria-hidden="true">{{ sujet|initiales_pour:user }}</span>
<span class="sujet__nom">{{ sujet|nom_pour:user }}</span>
```

## 4.5 L'API JSON

Trois points d'entrée, tous dans `forum/api.py` :

| Méthode et URL | Rôle | Réponse |
|---|---|---|
| `GET /api/sujets/<pk>/reponses/?depuis=<id>` | réponses publiées **après** la réponse `<id>` (rafraîchissement) | `{"reponses": [...], "dernier_id": 57}` |
| `POST /api/sujets/<pk>/reponses/` | publier une réponse | `201` + la réponse créée |
| `POST /api/publications/<pk>/vote/` | voter / retirer son vote | `{"score": 13, "a_vote": true}` |

### Une classe pour transformer une réponse en JSON

On ne renvoie **jamais** un modèle tel quel. On choisit les champs, et on
applique l'anonymat :

```python
# forum/api.py
"""API JSON appelée par script.js (fetch)."""
import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.timesince import timesince
from django.views import View

from .forms import ReponseForm
from .models import Publication, Sujet, Vote


class SerialiseurReponse:
    """Convertit une Reponse en dict JSON, selon le lecteur (anonymat)."""

    def __init__(self, lecteur):
        self.lecteur = lecteur

    def __call__(self, reponse):
        return {
            'id': reponse.pk,
            'auteur': reponse.nom_affiche_pour(self.lecteur),
            'anonyme': reponse.anonyme,
            'date': f'il y a {timesince(reponse.cree_le)}',
            'texte': reponse.contenu,          # texte brut : script.js l'insère avec textContent
            'score': getattr(reponse, 'score', 0),
        }


class ApiMixin(LoginRequiredMixin):
    """Pour l'API : 401 en JSON au lieu d'une redirection vers la page de connexion."""

    def handle_no_permission(self):
        return JsonResponse({'erreur': 'connexion requise'}, status=401)


class ReponsesApi(ApiMixin, View):
    """GET : nouvelles réponses d'un sujet. POST : publier une réponse."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.sujet = get_object_or_404(Sujet.objects.visibles(), pk=kwargs['pk'])
            if not (request.user.est_admin or request.user.est_membre(self.sujet.espace)):
                return JsonResponse({'erreur': 'interdit'}, status=403)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        try:
            depuis = int(request.GET.get('depuis', 0))
        except ValueError:
            depuis = 0
        nouvelles = (self.sujet.reponses.visibles()
                     .filter(pk__gt=depuis)
                     .select_related('auteur').avec_score()
                     .order_by('pk'))
        serialiser = SerialiseurReponse(request.user)
        donnees = [serialiser(r) for r in nouvelles]
        return JsonResponse({
            'reponses': donnees,
            'dernier_id': donnees[-1]['id'] if donnees else depuis,
        })

    def post(self, request, pk):
        if self.sujet.verrouille:
            return JsonResponse({'erreur': 'sujet verrouillé'}, status=403)
        form = ReponseForm(request.POST)
        if not form.is_valid():
            return JsonResponse({'erreurs': form.errors}, status=400)
        reponse = form.save(commit=False)
        reponse.sujet = self.sujet
        reponse.auteur = request.user
        reponse.save()
        return JsonResponse(SerialiseurReponse(request.user)(reponse), status=201)


class VoteApi(ApiMixin, View):
    """POST : ajoute le vote s'il n'existe pas, le retire sinon."""

    def post(self, request, pk):
        publication = get_object_or_404(Publication, pk=pk, supprime_le__isnull=True)
        espace = publication.espace_parent
        if not request.user.est_membre(espace) and not request.user.est_admin:
            return JsonResponse({'erreur': 'interdit'}, status=403)
        vote, cree = Vote.objects.get_or_create(utilisateur=request.user, publication=publication)
        if not cree:
            vote.delete()
        score = sum(publication.votes.values_list('valeur', flat=True))
        return JsonResponse({'score': score, 'a_vote': cree})
```

> **Pourquoi `pk__gt=depuis` ?** Les identifiants augmentent à chaque
> insertion. « Donne-moi les réponses dont l'id est plus grand que la
> dernière que j'ai » est donc une requête simple et rapide, sans gérer de
> dates ni de fuseaux horaires.

## 4.6 Brancher `script.js` sur l'API

### a) Le jeton CSRF

Django refuse tout `POST` sans jeton CSRF : c'est la protection contre un
site malveillant qui ferait poster l'utilisateur à son insu. Deux façons de
l'envoyer avec `fetch` :

- **Formulaire** : si le `<form>` contient `{% csrf_token %}`, alors
  `new FormData(formulaire)` inclut déjà le champ `csrfmiddlewaretoken`.
  Rien à faire de plus.
- **Bouton seul** (vote) : mettez le jeton dans `base.html`, puis envoyez-le
  dans l'en-tête `X-CSRFToken` :

```django
<meta name="csrf-token" content="{{ csrf_token }}" />
```

```js
// Dans la classe Outils
static jetonCsrf() {
	const meta = document.querySelector('meta[name="csrf-token"]');
	return meta ? meta.content : '';
}
```

### b) Les attributs à ajouter dans `sujet.html`

```django
<div data-liste-reponses
     data-url-api="{% url 'forum:api_reponses' pk=sujet.pk %}"
     data-dernier-id="{{ reponses.last.pk|default:0 }}">
  {% for reponse in reponses %}
    <article class="reponse{% if reponse == sujet.meilleure_reponse %} reponse--meilleure{% endif %}"
             data-id="{{ reponse.pk }}">
      …
      <button class="vote" type="button" data-url-vote="{% url 'forum:api_vote' pk=reponse.pk %}"
              aria-pressed="{% if reponse.pk in mes_votes %}true{% else %}false{% endif %}" …>
```

- `data-url-api` **allume** le rafraîchissement : `FilReponses` interroge
  cette adresse toutes les 5 s (et fait une pause quand l'onglet est caché).
- `data-id` permet au script de **ne pas afficher deux fois** une réponse
  (la nôtre, revenue par le rafraîchissement).
- `mes_votes` est un ensemble d'id calculé dans la vue :
  `set(Vote.objects.filter(utilisateur=user, publication__in=…).values_list('publication_id', flat=True))`.

⚠ Attention : `reponses` est trié par utilité, donc `reponses.last` n'est pas
forcément la plus récente. Calculez plutôt `dernier_id` dans la vue
(`max(r.pk for r in reponses)`).

### c) Les deux méthodes de `script.js` à modifier

**Publier une réponse** (`FilReponses.envoyer`) : remplacer l'ajout local par
un `fetch`, comme l'indique le commentaire `// Django : remplacer par` :

```js
async envoyer(evenement, formulaire) {
	evenement.preventDefault();
	// … vérification du champ (inchangée) …
	const reponse = await fetch(this.urlApi, { method: 'POST', body: new FormData(formulaire) });
	if (reponse.status === 201) {
		const r = await reponse.json();
		this.ajouter(r);
		this.dernierId = Math.max(this.dernierId, r.id);
		formulaire.reset();
		Annonce.afficher('Réponse publiée.');
	} else {
		Annonce.afficher('La réponse n\'a pas pu être publiée.');
	}
}
```

Côté template, le champ du formulaire doit s'appeler `contenu` (et non
`texte`), et le formulaire doit contenir `{% csrf_token %}`.

**Voter** (`Votes.voter`) : envoyer la requête, puis afficher **le score du
serveur** (et non un calcul local, qui peut être faux si quelqu'un d'autre a
voté entre-temps) :

```js
async voter(bouton) {
	const url = bouton.dataset.urlVote;
	if (!url) { /* mode maquette : comportement actuel */ return; }
	const reponse = await fetch(url, {
		method: 'POST',
		headers: { 'X-CSRFToken': Outils.jetonCsrf() },
	});
	if (!reponse.ok) { return; }
	const { score, a_vote: aVote } = await reponse.json();
	// … trouver [data-score-affiche] comme aujourd'hui, puis :
	affichage.textContent = String(score);
	bouton.setAttribute('aria-pressed', String(aVote));
}
```

### d) Vérifier à deux

1. Ouvrez le même sujet dans **deux navigateurs** (ou une fenêtre de
   navigation privée), connectés avec deux comptes.
2. Publiez une réponse d'un côté : elle apparaît de l'autre en 5 s au plus.
3. Dans l'onglet *Réseau* des outils de développement, vous voyez la requête
   `GET …/reponses/?depuis=…` partir toutes les 5 s, et un `[]` tant que rien
   ne change.

> **Pourquoi pas des WebSockets ?** Ils demandent Django Channels (une
> bibliothèque interdite) et un serveur ASGI. L'interrogation périodique est
> la solution **simple** de l'énoncé (« Simple is beautiful »). Elle
> convient tout à fait à quelques dizaines d'utilisateurs. Vous pouvez le
> justifier à l'oral.

## 4.7 Créer des espaces (salons)

Le cahier des charges cite la « création de salons ». C'est une page admin
(guide 5), mais la vue est simple :

```python
class CreerEspaceView(AdminMixin, CreateView):
    model = Espace
    fields = ['nom', 'slug', 'type', 'visibilite', 'anonymat_autorise', 'regles']
    template_name = 'moderation/espace_form.html'
    success_url = reverse_lazy('moderation:espaces')
```

Après la création, l'admin ajoute des membres et des modérateurs (formulaire
d'`Adhesion` ou invitations).

## 4.8 Tests à écrire pour ce guide

```python
class ApiReponsesTests(TestCase):
    def test_un_non_membre_recoit_403(self): …
    def test_depuis_ne_renvoie_que_les_nouvelles(self): …
    def test_anonymat_le_json_ne_contient_pas_le_vrai_nom(self):
        # publier une réponse anonyme avec A, lire l'API avec B (étudiant)
        self.assertNotIn('Lucas', reponse.content.decode())
    def test_vote_deux_fois_annule(self): …
```

Le test d'anonymat est le plus important : il prouve au jury que la promesse
de la FAQ est tenue.

[← 3 · Comptes et droits](03-comptes-et-droits.md) · [Sommaire](README.md) · Suivant : [5 · Modération →](05-moderation.md)
