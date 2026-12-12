# 5 · Modération, audit et pages d'administration

[← 4 · Forum et API](04-forum-et-api.md) · [Sommaire](README.md) · Suivant : [6 · Qualité, déploiement, rendu →](06-qualite-deploiement-rendu.md)

> **État au 10/12** · **fait** : modèles et vue de signalement. **Reste** : tout le reste, voir la [fiche de tâches](../a_faire/2-moderation-admin.md).
> Détail : [AVANCEMENT.md](../AVANCEMENT.md).

Pages concernées : dialogue « Signaler » de `sujet.html`,
`admin-tableau-de-bord.html`, `admin-utilisateurs.html`,
`admin-signalements.html`. C'est la **« fonction de modération »** et la
**« gestion des droits / compte admin »** du cahier des charges.

## 5.1 Le cycle de vie d'un signalement

```text
Étudiant ──« Signaler » (motif + commentaire)──► Signalement(statut=OUVERT)
                                                      │
          File « Ouverts · 5 » (regroupée par publication : « Signalé 3 fois »)
                                                      │ un modérateur ouvre le détail
                                                      │   └─ s'il affiche l'identité réelle ──► EntreeAudit(IDENTITE_CONSULTEE)
                                                      ▼
   Décision : Retirer le post │ Avertir l'auteur │ Suspendre 7 jours │ Classer sans suite
                                                      │
              tous les signalements de cette publication ──► statut=TRAITE, decision, traite_par, traite_le
                                                      └─► EntreeAudit(action correspondante)
```

## 5.2 Le journal d'audit : une petite classe de service

Plusieurs vues doivent écrire dans le journal. On centralise cela dans **une**
classe, pour ne pas répéter le code (et ne pas oublier l'adresse IP) :

```python
# moderation/services.py
"""Services de modération : journal d'audit et décisions."""
from datetime import timedelta

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from comptes.models import Utilisateur
from .models import EntreeAudit, Signalement


class JournalAudit:
    """Écrit une ligne dans le journal pour chaque action sensible."""

    @staticmethod
    def noter(request, action, cible):
        EntreeAudit.objects.create(
            acteur=request.user,
            action=action,
            cible_type=cible._meta.model_name,      # « publication », « utilisateur »…
            cible_id=cible.pk,
            adresse_ip=request.META.get('REMOTE_ADDR'),
        )


class Moderateur:
    """Applique une décision sur une publication signalée.

    Exemple :
        Moderateur(request).decider(publication, Signalement.Decision.RETIRE)
    """

    DUREE_SUSPENSION = timedelta(days=7)

    def __init__(self, request):
        self.request = request

    @transaction.atomic
    def decider(self, publication, decision):
        """Applique la décision puis clôt tous les signalements ouverts de la publication."""
        auteur = publication.auteur
        if decision == Signalement.Decision.RETIRE:
            publication.retirer()
            JournalAudit.noter(self.request, EntreeAudit.Action.PUBLICATION_RETIREE, publication)
        elif decision == Signalement.Decision.AVERTI:
            send_mail('Avertissement sur Agora',
                      'Une de tes publications a été signalée et ne respecte pas les règles.',
                      None, [auteur.email])
            JournalAudit.noter(self.request, EntreeAudit.Action.AVERTISSEMENT, auteur)
        elif decision == Signalement.Decision.SUSPENDU:
            auteur.statut = Utilisateur.Statut.SUSPENDU
            auteur.suspendu_jusqu_au = timezone.now() + self.DUREE_SUSPENSION
            auteur.save(update_fields=['statut', 'suspendu_jusqu_au', 'is_active'])
            JournalAudit.noter(self.request, EntreeAudit.Action.SUSPENSION, auteur)
        else:
            JournalAudit.noter(self.request, EntreeAudit.Action.SIGNALEMENT_CLASSE, publication)

        publication.signalements.filter(statut=Signalement.Statut.OUVERT).update(
            statut=Signalement.Statut.TRAITE, decision=decision,
            traite_par=self.request.user, traite_le=timezone.now())
```

`@transaction.atomic` : si une étape échoue (par exemple l'envoi de l'e-mail),
**rien** n'est enregistré. On n'obtient jamais un post retiré avec un
signalement resté « ouvert ».

> **Pourquoi une classe `Moderateur` plutôt que tout dans la vue ?** La vue
> ne fait que lire le formulaire et rediriger. La règle métier (« suspendre =
> statut + date + audit + clore les signalements ») est ainsi testable seule.
> On peut la réutiliser, par exemple depuis l'admin Django ou une commande.
> C'est le « pensez objet » de l'énoncé.

## 5.3 Signaler (côté étudiant)

```python
# moderation/views.py
"""Vues de modération et d'administration."""
import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import ListView, TemplateView

from comptes.models import Utilisateur
from comptes.permissions import AdminMixin
from forum.models import Espace, Publication, Sujet
from .models import EntreeAudit, Signalement
from .services import JournalAudit, Moderateur


class SignalerView(LoginRequiredMixin, View):
    """POST du dialogue « Signaler » : un signalement par personne et par publication."""

    def post(self, request, pk):
        publication = get_object_or_404(Publication, pk=pk, supprime_le__isnull=True)
        if not request.user.est_membre(publication.espace_parent):
            raise PermissionDenied
        motif = request.POST.get('motif')
        if motif not in Signalement.Motif.values:
            messages.error(request, 'Choisis un motif.')
        else:
            Signalement.objects.get_or_create(
                publication=publication, emetteur=request.user,
                defaults={'motif': motif, 'commentaire': request.POST.get('detail', '')[:1000]})
            messages.success(request, "Merci ! Les modérateurs de l'espace vont regarder.")
        sujet = publication.concrete if isinstance(publication.concrete, Sujet) \
            else publication.concrete.sujet
        return redirect(sujet)
```

Dans `sujet.html`, chaque bouton « Signaler » doit dire **quelle**
publication il vise. Le plus simple : un `data-publication="{{ reponse.pk }}"`
sur le bouton. `Dialogues` (dans `script.js`) recopie ensuite cette valeur
dans l'`action` du formulaire du dialogue à l'ouverture
(`/moderation/publications/<pk>/signaler/`). Le formulaire du dialogue passe
en `method="post"` avec `{% csrf_token %}`. Les `value` des boutons radio
(`corrige`, `harcelement`, `spam`, `hors-sujet`, `donnees`) correspondent
déjà à `Signalement.Motif`.

## 5.4 La file et le détail des signalements

La maquette affiche « Signalé **3 fois** » : la file liste des
**publications**, chacune avec le nombre de signalements ouverts. On
l'obtient avec `annotate` :

```python
# moderation/views.py (suite)
class SignalementsView(AdminMixin, TemplateView):
    """admin-signalements.html : file à gauche, détail à droite (?p=<id publication>)."""

    template_name = 'moderation/signalements.html'

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        statut = self.request.GET.get('statut', Signalement.Statut.OUVERT)
        filtre = Q(signalements__statut=statut) if statut != 'tous' else None
        file = (Publication.objects
                .filter(signalements__isnull=False)
                .annotate(nb_signalements=Count('signalements', filter=filtre),
                          dernier=Max('signalements__signale_le'))
                .filter(nb_signalements__gt=0)
                .order_by('-dernier'))
        choisie = file.filter(pk=self.request.GET.get('p')).first() or file.first()
        contexte.update(file=file, choisie=choisie, statut=statut,
                        nb_ouverts=Signalement.objects.filter(statut='ouvert').count())
        if choisie:
            contexte['motifs'] = choisie.signalements.select_related('emetteur')
            # La page montre le bloc « Identité réelle » : on le trace.
            if choisie.anonyme:
                JournalAudit.noter(self.request, EntreeAudit.Action.IDENTITE_CONSULTEE, choisie)
        return contexte


class DecisionView(AdminMixin, View):
    """POST des boutons « Retirer le post », « Avertir », « Suspendre », « Classer »."""

    def post(self, request, pk):
        publication = get_object_or_404(Publication, pk=pk)
        decision = request.POST.get('decision')
        if decision not in Signalement.Decision.values:
            messages.error(request, 'Décision inconnue.')
        else:
            Moderateur(request).decider(publication, decision)
            messages.success(request, f'Décision enregistrée : {Signalement.Decision(decision).label}.')
        return redirect('moderation:signalements')
```

Dans le template, les liens de la file deviennent `href="?p={{ pub.pk }}"`,
avec `aria-current="true"` si `pub == choisie`. Les quatre boutons de décision
sont dans **un** formulaire et portent chacun leur valeur :

```django
<form class="decision" method="post" action="{% url 'moderation:decision' pk=choisie.pk %}">
  {% csrf_token %}
  <button class="btn btn--rouge" name="decision" value="retire">Retirer le post</button>
  <button class="btn btn--crayon" name="decision" value="averti">Avertir l'auteur</button>
  <button class="btn btn--crayon" name="decision" value="suspendu">Suspendre 7 jours</button>
  <button class="btn btn--lien" name="decision" value="classe">Classer sans suite</button>
</form>
```

Le bouton cliqué envoie son `name=value`. Pas besoin de JavaScript : la classe
`Moderation` de `script.js` ne sert qu'à la maquette statique.

> **Modérateurs d'espace** : ici, la page est réservée aux admins
> (`AdminMixin`). Pour l'ouvrir aussi aux modérateurs, filtrez la file sur
> leurs espaces (`publication__comme_sujet__espace__in=…` ou
> `publication__comme_reponse__sujet__espace__in=…`) et vérifiez
> `user.peut_moderer(publication.espace_parent)` dans `DecisionView`.

## 5.5 Le tableau de bord

Chaque chiffre de la maquette correspond à une requête :

```python
# moderation/views.py (suite)
class TableauDeBordView(AdminMixin, TemplateView):
    template_name = 'moderation/tableau_de_bord.html'

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        il_y_a_7_jours = timezone.now() - timedelta(days=7)
        etudiants = Utilisateur.objects.filter(role_global=Utilisateur.Role.ETUDIANT)
        en_attente = etudiants.filter(statut=Utilisateur.Statut.EN_ATTENTE)

        activite = (Espace.objects
                    .annotate(nb=Count('sujets', filter=Q(sujets__cree_le__gte=il_y_a_7_jours)))
                    .order_by('-nb'))
        contexte.update(
            nb_inscrits=etudiants.exclude(statut=Utilisateur.Statut.EN_ATTENTE).count(),
            nouveaux=etudiants.filter(date_joined__gte=il_y_a_7_jours).count(),
            nb_attente=en_attente.count(),
            plus_ancienne=en_attente.order_by('date_joined').first(),
            nb_signalements=Signalement.objects.filter(statut='ouvert').count(),
            nb_sujets=Sujet.objects.filter(cree_le__gte=il_y_a_7_jours).count(),
            activite=activite,
            activite_max=max((e.nb for e in activite), default=1) or 1,
            inscriptions=en_attente.prefetch_related('adhesions__espace')[:4],
        )
        return contexte
```

Les barres d'activité se dessinent en CSS à partir de deux nombres :

```django
{% for e in activite %}
<li class="barre" style="--valeur: {{ e.nb }}; --max: {{ activite_max }}">
  <span class="barre__espace">{{ e.nom }}</span>
  <span class="barre__piste">
    <span class="barre__trait surligneur--{% cycle 'jaune' 'rose' 'vert' 'bleu' %}"></span>
    <span class="barre__valeur">{{ e.nb }}</span>
  </span>
</li>
{% endfor %}
```

### Valider les inscriptions

```python
# moderation/views.py (suite)
class ValiderInscriptionsView(AdminMixin, View):
    """POST de « Valider la sélection » : cases name="ids" cochées dans le tableau."""

    def post(self, request):
        comptes = Utilisateur.objects.filter(pk__in=request.POST.getlist('ids'),
                                             statut=Utilisateur.Statut.EN_ATTENTE)
        for compte in comptes:
            compte.statut = Utilisateur.Statut.ACTIF
            compte.save()                       # save() repasse is_active à True
            JournalAudit.noter(request, EntreeAudit.Action.INSCRIPTION_VALIDEE, compte)
        messages.success(request, f'{len(comptes)} inscription(s) validée(s).')
        return redirect('moderation:tableau')
```

On n'utilise pas `update()` : il ne passe pas par `save()`, et `is_active`
resterait à `False`. Ajoutez une colonne de cases `<input type="checkbox"
name="ids" value="{{ u.pk }}">` dans le tableau, et entourez la section d'un
`<form method="post">`.

## 5.6 La page Utilisateurs : filtres, pagination, export CSV

```python
# moderation/views.py (suite)
class UtilisateursView(AdminMixin, ListView):
    """admin-utilisateurs.html : recherche ?q=, onglet ?statut=, 7 par page."""

    template_name = 'moderation/utilisateurs.html'
    context_object_name = 'utilisateurs'
    paginate_by = 7

    def get_queryset(self):
        qs = Utilisateur.objects.prefetch_related('adhesions__espace').order_by('last_name')
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q)
                           | Q(email__icontains=q) | Q(espaces__nom__icontains=q)).distinct()
        statut = self.request.GET.get('statut')
        if statut == 'moderateur':
            qs = qs.filter(adhesions__role_espace='moderateur').distinct()
        elif statut in Utilisateur.Statut.values:
            qs = qs.filter(statut=statut)
        return qs

    def get(self, request, *args, **kwargs):
        if request.GET.get('format') == 'csv':
            return self.exporter_csv()
        return super().get(request, *args, **kwargs)

    def exporter_csv(self):
        """« Exporter (CSV) » : module csv de la bibliothèque standard, sans dépendance."""
        reponse = HttpResponse(content_type='text/csv; charset=utf-8')
        reponse['Content-Disposition'] = 'attachment; filename="utilisateurs.csv"'
        ecrivain = csv.writer(reponse, delimiter=';')
        ecrivain.writerow(['Nom', 'E-mail', 'Rôle', 'Statut', 'Inscription'])
        for u in self.get_queryset():
            ecrivain.writerow([str(u), u.email, u.get_role_global_display(),
                               u.get_statut_display(), u.date_joined.date()])
        return reponse
```

Grâce à `paginate_by`, le template reçoit `page_obj` :
« page {{ page_obj.number }} sur {{ page_obj.paginator.num_pages }} ». Les
boutons Précédent / Suivant ne s'affichent que si `page_obj.has_previous` /
`has_next`. Pensez à **garder `q` et `statut`** dans les liens de pagination
(`?page=2&q={{ request.GET.q|urlencode }}&statut=…`).

## 5.7 Les URL

```python
# moderation/urls.py
from django.urls import path
from . import views

app_name = 'moderation'

urlpatterns = [
    path('', views.TableauDeBordView.as_view(), name='tableau'),
    path('inscriptions/valider/', views.ValiderInscriptionsView.as_view(), name='valider_inscriptions'),
    path('utilisateurs/', views.UtilisateursView.as_view(), name='utilisateurs'),
    path('signalements/', views.SignalementsView.as_view(), name='signalements'),
    path('publications/<int:pk>/decision/', views.DecisionView.as_view(), name='decision'),
    path('publications/<int:pk>/signaler/', views.SignalerView.as_view(), name='signaler'),
]
```

## 5.8 Ce qu'il faut pouvoir expliquer au jury

- **Anonymat** : le nom réel est stocké, mais il n'est montré qu'aux admins
  (`nom_affiche_pour`). Chaque fois qu'un admin le voit, une `EntreeAudit`
  est créée. Le journal est consultable (page « Journal d'audit », simple
  `ListView` sur `EntreeAudit`).
- **Défense en profondeur** : le bouton est masqué dans le template **et** la
  vue vérifie le droit (`AdminMixin`) **et** la décision est validée contre
  `Signalement.Decision.values`.
- **Atomicité** : une décision = une transaction.
- **Pas de suppression définitive** : `supprime_le`. On garde la preuve et on
  peut revenir en arrière.

[← 4 · Forum et API](04-forum-et-api.md) · [Sommaire](README.md) · Suivant : [6 · Qualité, déploiement, rendu →](06-qualite-deploiement-rendu.md)
