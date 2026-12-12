from django.conf import settings
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur
from .models import Adhesion, Cours, Espace, Reponse, Sujet, Vote


@override_settings(
    STORAGES={
        **settings.STORAGES,
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    },
)
class PagesForumTests(TestCase):
    def test_fil_s_affiche_sans_erreur_de_syntaxe_de_template(self):
        utilisateur = Utilisateur.objects.create_user(
            'fil@uha.fr',
            'MotDePasse!2026',
            statut=Utilisateur.Statut.ACTIF,
        )
        self.client.force_login(utilisateur)
        response = self.client.get(reverse('forum:fil'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-liste-sujets')

    def test_fil_global_affiche_les_posts_de_tous_les_espaces_accessibles(self):
        utilisateur = Utilisateur.objects.create_user(
            'global@uha.fr',
            'MotDePasse!2026',
            statut=Utilisateur.Statut.ACTIF,
        )
        espaces = [
            Espace.objects.create(
                nom=f'Espace {n}',
                slug=f'espace-{n}',
                type=Espace.Type.PROMO,
            )
            for n in range(1, 4)
        ]
        for espace in espaces[:2]:
            Adhesion.objects.create(utilisateur=utilisateur, espace=espace)
            Sujet.objects.create(
                espace=espace,
                auteur=utilisateur,
                titre=f'Post de {espace.nom}',
                contenu='Contenu',
            )
        Sujet.objects.create(
            espace=espaces[2],
            auteur=utilisateur,
            titre='Post d’un espace inaccessible',
            contenu='Contenu',
        )
        self.client.force_login(utilisateur)

        response = self.client.get(reverse('forum:fil'))

        self.assertContains(response, 'Post de Espace 1')
        self.assertContains(response, 'Post de Espace 2')
        self.assertNotContains(response, 'Post d’un espace inaccessible')

    def test_fil_affiche_le_compte_connecte_et_ses_details(self):
        utilisateur = Utilisateur.objects.create_user(
            'camille.martin@uha.fr',
            'MotDePasse!2026',
            first_name='Camille',
            last_name='Martin',
            pseudo='cam',
            statut=Utilisateur.Statut.ACTIF,
        )
        self.client.force_login(utilisateur)

        response = self.client.get(reverse('forum:fil'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Camille Martin')
        self.assertContains(response, 'CM')
        self.assertContains(response, 'data-ouvre-dialogue="dialogue-compte"')
        self.assertContains(response, 'id="dialogue-compte"')
        self.assertContains(response, 'Se déconnecter')
        self.assertContains(response, 'action="/deconnexion/"')
        self.assertContains(response, 'camille.martin@uha.fr')
        self.assertContains(response, 'cam')
        self.assertContains(response, 'Actif')

    def test_sujet_affiche_le_sujet_demande_et_revient_a_son_espace(self):
        espace = Espace.objects.create(
            nom='ENSISA · 1A IR',
            slug='ensisa-1a-ir-detail',
            type=Espace.Type.PROMO,
        )
        utilisateur = Utilisateur.objects.create_user(
            'detail@uha.fr',
            'MotDePasse!2026',
            first_name='Camille',
            statut=Utilisateur.Statut.ACTIF,
        )
        Adhesion.objects.create(utilisateur=utilisateur, espace=espace)
        sujet = Sujet.objects.create(
            espace=espace,
            auteur=utilisateur,
            titre='Mon sujet spécifique',
            contenu='Contenu spécifique du sujet',
        )
        self.client.force_login(utilisateur)

        fil = self.client.get(espace.get_absolute_url())
        self.assertContains(fil, f'href="{sujet.get_absolute_url()}"')
        detail = self.client.get(sujet.get_absolute_url())

        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'Mon sujet spécifique')
        self.assertContains(detail, f'href="{espace.get_absolute_url()}"')
        self.assertNotContains(detail, "Complexité d'un parcours d'arbre")

    def test_deconnexion_est_post_seulement_et_termine_la_session(self):
        utilisateur = Utilisateur.objects.create_user(
            'logout@uha.fr',
            'MotDePasse!2026',
            statut=Utilisateur.Statut.ACTIF,
        )
        self.client.force_login(utilisateur)

        get_response = self.client.get(reverse('comptes:deconnexion'))
        self.assertEqual(get_response.status_code, 405)

        post_response = self.client.post(reverse('comptes:deconnexion'))
        self.assertRedirects(post_response, reverse('comptes:connexion'))
        self.assertNotIn('_auth_user_id', self.client.session)


class DonneesDemoTests(TestCase):
    def test_cree_les_trois_espaces_promo_de_la_maquette(self):
        call_command('donnees_demo')

        noms = list(
            Espace.objects.filter(type=Espace.Type.PROMO)
            .order_by('nom')
            .values_list('nom', flat=True)
        )
        self.assertEqual(
            noms,
            ['ENSISA · 1A IR', 'ENSISA · 2A IR', 'ENSISA · 3A IR'],
        )


@override_settings(
    STORAGES={
        **settings.STORAGES,
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    },
)
class ApiReponsesTests(TestCase):
    def setUp(self):
        self.espace = Espace.objects.create(
            nom='ENSISA · 1A IR',
            slug='ensisa-1a-ir',
            type=Espace.Type.PROMO,
        )
        self.a = Utilisateur.objects.create_user(
            'lucas@uha.fr',
            'MotDePasse!2026',
            first_name='Lucas',
            last_name='Martin',
            statut=Utilisateur.Statut.ACTIF,
        )
        self.b = Utilisateur.objects.create_user(
            'sarah@uha.fr',
            'MotDePasse!2026',
            first_name='Sarah',
            last_name='Bernard',
            statut=Utilisateur.Statut.ACTIF,
        )
        Adhesion.objects.create(utilisateur=self.a, espace=self.espace)
        Adhesion.objects.create(utilisateur=self.b, espace=self.espace)
        self.sujet = Sujet.objects.create(
            espace=self.espace,
            auteur=self.a,
            titre='Question',
            contenu='Détails',
        )

    def test_un_non_membre_recoit_403(self):
        autre = Utilisateur.objects.create_user(
            'autre@uha.fr',
            'MotDePasse!2026',
            statut=Utilisateur.Statut.ACTIF,
        )
        self.client.force_login(autre)
        response = self.client.get(
            reverse('forum:api_reponses', kwargs={'pk': self.sujet.pk})
        )
        self.assertEqual(response.status_code, 403)

    def test_depuis_ne_renvoie_que_les_nouvelles(self):
        premiere = Reponse.objects.create(
            sujet=self.sujet, auteur=self.a, contenu='Première'
        )
        seconde = Reponse.objects.create(
            sujet=self.sujet, auteur=self.b, contenu='Seconde'
        )
        self.client.force_login(self.b)
        response = self.client.get(
            reverse('forum:api_reponses', kwargs={'pk': self.sujet.pk}),
            {'depuis': premiere.pk},
        )
        data = response.json()
        self.assertEqual([item['id'] for item in data['reponses']], [seconde.pk])

    def test_anonymat_ne_revele_pas_le_vrai_nom(self):
        Reponse.objects.create(
            sujet=self.sujet,
            auteur=self.a,
            contenu='Texte confidentiel',
            anonyme=True,
        )
        self.client.force_login(self.b)
        response = self.client.get(
            reverse('forum:api_reponses', kwargs={'pk': self.sujet.pk})
        )
        self.assertNotIn('Lucas', response.content.decode())
        self.assertIn('Étudiant anonyme', response.content.decode())

    def test_vote_deux_fois_annule(self):
        reponse = Reponse.objects.create(
            sujet=self.sujet, auteur=self.a, contenu='Réponse'
        )
        self.client.force_login(self.b)
        url = reverse('forum:api_vote', kwargs={'pk': reponse.pk})
        premier = self.client.post(url)
        second = self.client.post(url)
        self.assertEqual(premier.json(), {'score': 1, 'a_vote': True})
        self.assertEqual(second.json(), {'score': 0, 'a_vote': False})

    def test_auteur_peut_supprimer_son_sujet_et_ses_reponses(self):
        reponse = Reponse.objects.create(
            sujet=self.sujet, auteur=self.b, contenu='Réponse'
        )
        self.client.force_login(self.a)

        response = self.client.post(
            reverse(
                'forum:supprimer_publication',
                kwargs={'pk': self.sujet.pk},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.sujet.refresh_from_db()
        reponse.refresh_from_db()
        self.assertIsNotNone(self.sujet.supprime_le)
        self.assertIsNotNone(reponse.supprime_le)

    def test_un_membre_ne_peut_pas_supprimer_le_sujet_d_un_autre(self):
        self.client.force_login(self.b)

        response = self.client.post(
            reverse(
                'forum:supprimer_publication',
                kwargs={'pk': self.sujet.pk},
            )
        )

        self.assertEqual(response.status_code, 403)
        self.sujet.refresh_from_db()
        self.assertIsNone(self.sujet.supprime_le)

    def test_admin_peut_supprimer_le_sujet_d_un_autre(self):
        admin = Utilisateur.objects.create_user(
            'admin@example.com',
            'MotDePasse!2026',
            role_global=Utilisateur.Role.ADMIN,
            statut=Utilisateur.Statut.ACTIF,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse(
                'forum:supprimer_publication',
                kwargs={'pk': self.sujet.pk},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.sujet.refresh_from_db()
        self.assertIsNotNone(self.sujet.supprime_le)

    def test_supprimer_meilleure_reponse_reouvre_le_sujet(self):
        reponse = Reponse.objects.create(
            sujet=self.sujet, auteur=self.a, contenu='Meilleure réponse'
        )
        self.sujet.valider(reponse)
        self.client.force_login(self.a)

        response = self.client.post(
            reverse(
                'forum:supprimer_publication',
                kwargs={'pk': reponse.pk},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.sujet.refresh_from_db()
        self.assertIsNone(self.sujet.meilleure_reponse)
        self.assertEqual(self.sujet.statut, Sujet.Statut.OUVERT)

    def test_creer_sujet_redirige_vers_le_fil_et_reste_affiche(self):
        self.client.force_login(self.a)
        response = self.client.post(
            reverse('forum:creer_sujet', kwargs={'slug': self.espace.slug}),
            {
                'titre': 'Nouveau sujet',
                'contenu': 'Voici les détails',
                'anonyme': False,
            },
        )
        sujet = Sujet.objects.get(titre='Nouveau sujet')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.espace.get_absolute_url())
        self.assertTrue(
            Sujet.objects.visibles()
            .filter(espace=self.espace, titre='Nouveau sujet')
            .exists()
        )

    def test_cours_du_post_reste_associe_a_son_espace(self):
        autre_espace = Espace.objects.create(
            nom='ENSISA · 2A IR',
            slug='ensisa-2a-ir',
            type=Espace.Type.PROMO,
        )
        cours = Cours.objects.create(
            espace=autre_espace,
            intitule='Cours de 2A',
        )
        Adhesion.objects.create(utilisateur=self.a, espace=autre_espace)
        self.client.force_login(self.a)
        response = self.client.post(
            reverse('forum:creer_sujet', kwargs={'slug': autre_espace.slug}),
            {
                'titre': 'Question de 2A',
                'contenu': 'Détails de 2A',
                'cours': cours.pk,
            },
        )
        self.assertEqual(response.status_code, 302)
        sujet = Sujet.objects.get(titre='Question de 2A')
        self.assertEqual(sujet.espace, autre_espace)
        self.assertEqual(sujet.cours, cours)
        fil = self.client.get(autre_espace.get_absolute_url(), {'cours': cours.pk})
        self.assertContains(fil, 'Question de 2A')
        self.assertContains(fil, 'Cours de 2A')
