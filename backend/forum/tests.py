from django.core.management import call_command
from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur
from .models import Adhesion, Cours, Espace, Notification, Reponse, Sujet, Vote


class PagesForumTests(TestCase):
    def test_visiteur_anonyme_redirige_vers_la_connexion(self):
        for nom in ('forum:fil', 'forum:sujet'):
            with self.subTest(page=nom):
                url = reverse(nom)
                self.assertRedirects(self.client.get(url),
                                     f"{reverse('comptes:connexion')}?next={url}")

    def test_sujet_s_affiche_pour_un_compte_connecte(self):
        utilisateur = Utilisateur.objects.create_user(
            'lecteur@uha.fr', 'MotDePasse!2026', statut=Utilisateur.Statut.ACTIF)
        self.client.force_login(utilisateur)

        self.assertEqual(self.client.get(reverse('forum:sujet')).status_code, 200)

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


class CycleSujetTests(TestCase):
    """Créer un sujet, le voir dans le fil, l'ouvrir, filtrer."""

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.promo = Espace.objects.get(slug='ensisa-1a-ir')
        cls.ecole = Espace.objects.get(slug='ensisa-tous')
        cls.autre_promo = Espace.objects.get(slug='ensisa-2a-ir')
        cls.algo = Cours.objects.get(intitule='Algo & structures')
        cls.sujet_de_sarah = Sujet.objects.create(
            espace=cls.promo, auteur=cls.sarah, titre='Examen de maths', contenu='Quand ?')
        cls.sujet_cache = Sujet.objects.create(
            espace=cls.autre_promo, auteur=cls.sarah, titre='Réservé aux 2A', contenu='x')

    def setUp(self):
        self.client.force_login(self.lucas)

    def publier(self, **champs):
        """Envoie le formulaire « Écrire un sujet »."""
        donnees = {'espace': self.promo.pk, 'titre': 'Mon titre', 'contenu': 'Mon texte'}
        return self.client.post(reverse('forum:fil'), {**donnees, **champs})

    def titres(self, adresse='/fil/', **parametres):
        """Titres affichés par le fil, dans l'ordre."""
        reponse = self.client.get(adresse, parametres)
        return [sujet.titre for sujet in reponse.context['sujets']]

    def test_publier_enregistre_le_sujet_et_ouvre_sa_page(self):
        reponse = self.publier(cours=self.algo.pk, anonyme='on')

        sujet = Sujet.objects.get(titre='Mon titre')
        self.assertEqual((sujet.auteur, sujet.espace, sujet.cours, sujet.anonyme),
                         (self.lucas, self.promo, self.algo, True))
        self.assertRedirects(reponse, f'/sujets/{sujet.pk}/')

    def test_publier_dans_l_espace_ouvert_a_toute_l_ecole(self):
        self.publier(espace=self.ecole.pk)

        self.assertEqual(Sujet.objects.get(titre='Mon titre').espace, self.ecole)

    def test_publication_refusee(self):
        cas = {
            'formation dont on n\'est pas membre': ({'espace': self.autre_promo.pk}, 'espace'),
            'cours d\'une autre formation': (
                {'espace': self.ecole.pk, 'cours': self.algo.pk}, 'cours'),
            'titre vide': ({'titre': ''}, 'titre'),
        }
        for nom, (champs, champ_en_erreur) in cas.items():
            with self.subTest(nom):
                reponse = self.publier(**champs)

                self.assertEqual(reponse.status_code, 200)
                self.assertIn(champ_en_erreur, reponse.context['form'].errors)
                self.assertContains(reponse, 'data-ouvre-au-chargement')
        self.assertEqual(Sujet.objects.count(), 3)

    def test_compte_suspendu_ne_peut_pas_publier(self):
        self.lucas.statut = Utilisateur.Statut.SUSPENDU
        self.lucas.save()

        self.assertRedirects(self.publier(), reverse('comptes:connexion'))
        self.assertFalse(Sujet.objects.filter(titre='Mon titre').exists())

    def test_le_titre_du_fil_mene_a_la_page_du_sujet(self):
        adresse = self.sujet_de_sarah.get_absolute_url()

        self.assertContains(self.client.get('/fil/'), f'href="{adresse}"')
        self.assertContains(self.client.get(adresse), 'Quand ?')

    def test_sujet_et_espace_inaccessibles(self):
        self.assertNotIn('Réservé aux 2A', self.titres())
        self.assertEqual(self.client.get(self.sujet_cache.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(self.autre_promo.get_absolute_url()).status_code, 404)

    def test_un_administrateur_voit_toutes_les_formations(self):
        admin = Utilisateur.objects.create_superuser('admin@uha.fr', 'MotDePasse!2026')
        self.client.force_login(admin)

        self.assertIn('Réservé aux 2A', self.titres())

    def test_filtres(self):
        complexite = Sujet.objects.get(titre__startswith='Complexité').titre
        Vote.objects.create(utilisateur=self.lucas, publication=Sujet.objects.get(
            titre__startswith='Complexité'))
        cas = [
            ({}, ['Examen de maths', complexite]),
            ({'filtre': 'miens'}, [complexite]),
            ({'filtre': 'autres'}, ['Examen de maths']),
            ({'filtre': 'sans-reponse'}, ['Examen de maths']),
            ({'filtre': 'populaires'}, [complexite, 'Examen de maths']),
            ({'filtre': 'epingles'}, []),
            ({'q': 'exam'}, ['Examen de maths']),
            ({'cours': self.algo.pk}, [complexite]),
            ({'filtre': 'autres', 'cours': self.algo.pk}, []),
            ({'filtre': 'inconnu', 'cours': 'abc'}, ['Examen de maths', complexite]),
        ]
        for parametres, attendus in cas:
            with self.subTest(parametres):
                self.assertEqual(self.titres(**parametres), attendus)

    def test_la_page_d_un_espace_ne_montre_que_ses_sujets(self):
        self.publier(espace=self.ecole.pk)

        self.assertEqual(self.titres(self.ecole.get_absolute_url()), ['Mon titre'])

    def test_auteur_anonyme_cache_aux_etudiants(self):
        Sujet.objects.filter(pk=self.sujet_de_sarah.pk).update(anonyme=True)

        for adresse in ('/fil/?filtre=autres', self.sujet_de_sarah.get_absolute_url()):
            with self.subTest(adresse):
                reponse = self.client.get(adresse)

                self.assertContains(reponse, 'Étudiant anonyme')
                self.assertNotContains(reponse, 'sarah.bernard')


class ReponsesEtNotificationsTests(TestCase):
    """Répondre à un sujet, rafraîchir les réponses, être prévenu."""

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.promo = Espace.objects.get(slug='ensisa-1a-ir')
        cls.nina = Utilisateur.objects.create_user(
            'nina@uha.fr', 'MotDePasse!2026', first_name='Nina', last_name='Roux',
            statut=Utilisateur.Statut.ACTIF)
        Adhesion.objects.create(utilisateur=cls.nina, espace=cls.promo)
        cls.sujet = Sujet.objects.create(
            espace=cls.promo, auteur=cls.lucas, titre='Salle du TD ?', contenu='Où ?')
        cls.adresse = f'/sujets/{cls.sujet.pk}/'
        cls.adresse_json = f'{cls.adresse}reponses/'

    def repondre(self, qui, texte='En B204.', **champs):
        self.client.force_login(qui)
        return self.client.post(self.adresse, {'contenu': texte, **champs})

    def prevenus(self):
        """Comptes qui ont une notification non lue."""
        return set(Notification.objects.non_lues().values_list('destinataire__email', flat=True))

    def test_la_reponse_est_enregistree_et_visible(self):
        reponse = self.repondre(self.sarah)

        creee = self.sujet.reponses.get()
        self.assertEqual((creee.auteur, creee.contenu), (self.sarah, 'En B204.'))
        self.assertRedirects(reponse, f'{self.adresse}#reponse-{creee.pk}')
        self.assertContains(self.client.get(self.adresse), 'En B204.')

    def test_sont_prevenus_l_auteur_et_les_participants_sauf_soi(self):
        self.repondre(self.sarah)
        self.assertEqual(self.prevenus(), {'lucas.martin@uha.fr'})

        Notification.objects.all().delete()
        self.repondre(self.nina)
        self.assertEqual(self.prevenus(), {'lucas.martin@uha.fr', 'sarah.bernard@uha.fr'})

    def test_compteur_puis_lecture_en_ouvrant_le_sujet(self):
        self.repondre(self.sarah)
        self.client.force_login(self.lucas)

        self.assertContains(self.client.get('/fil/'), 'Notifications (1 non lues)')
        page = self.client.get('/notifications/')
        self.assertContains(page, 'Sarah Bernard')
        self.assertContains(page, 'Salle du TD ?')
        self.assertContains(self.client.get(self.adresse), 'Notifications (0 non lues)')
        self.assertEqual(self.prevenus(), set())

    def test_tout_marquer_comme_lu(self):
        self.repondre(self.sarah)
        self.client.force_login(self.lucas)

        self.assertRedirects(self.client.post('/notifications/'), '/notifications/')
        self.assertEqual(self.prevenus(), set())

    def test_un_anonyme_reste_anonyme(self):
        self.repondre(self.sarah, anonyme='on')
        self.client.force_login(self.lucas)

        for adresse in ('/notifications/', self.adresse_json, self.adresse):
            with self.subTest(adresse):
                contenu = self.client.get(adresse).content.decode()

                self.assertNotIn('Sarah', contenu)
                self.assertNotIn('sarah.bernard', contenu)

    def test_rafraichissement_ne_renvoie_que_les_nouvelles(self):
        self.repondre(self.sarah, 'première')
        premiere = self.sujet.reponses.get().pk
        self.repondre(self.nina, 'seconde\r\nligne')
        self.client.force_login(self.lucas)

        reponses = self.client.get(self.adresse_json, {'depuis': premiere}).json()['reponses']

        self.assertEqual([(r['auteur'], r['texte']) for r in reponses],
                         [('Nina Roux', 'seconde\nligne')])

    def test_rafraichissement_autorise_la_suppression_a_l_auteur_et_aux_admins(self):
        self.repondre(self.sarah)
        reponse = self.sujet.reponses.get()
        adresse_suppression = reverse('forum:supprimer', args=[reponse.pk])

        for utilisateur, peut_supprimer in (
            (self.sarah, True),
            (self.lucas, False),
            (
                Utilisateur.objects.create_user(
                    'admin@example.com',
                    'MotDePasse!2026',
                    role_global=Utilisateur.Role.ADMIN,
                    statut=Utilisateur.Statut.ACTIF,
                ),
                True,
            ),
        ):
            with self.subTest(utilisateur=utilisateur.email):
                self.client.force_login(utilisateur)
                donnees = self.client.get(self.adresse_json).json()['reponses'][0]
                self.assertEqual(
                    donnees['supprimer'],
                    adresse_suppression if peut_supprimer else '',
                )

    def test_reponses_refusees(self):
        espace_ferme = Sujet.objects.create(
            espace=Espace.objects.get(slug='ensisa-2a-ir'), auteur=self.sarah,
            titre='2A', contenu='x')
        self.client.force_login(self.lucas)
        for adresse in (espace_ferme.get_absolute_url(), f'/sujets/{espace_ferme.pk}/reponses/'):
            with self.subTest(adresse):
                self.assertEqual(self.client.get(adresse).status_code, 404)
        self.assertEqual(
            self.client.post(espace_ferme.get_absolute_url(), {'contenu': 'x'}).status_code, 404)

        self.assertEqual(self.repondre(self.sarah, '   ').status_code, 200)

        Sujet.objects.filter(pk=self.sujet.pk).update(verrouille=True)
        self.assertEqual(self.repondre(self.sarah).status_code, 403)

        self.assertEqual(Reponse.objects.filter(sujet__in=[self.sujet, espace_ferme]).count(), 0)

    def test_anonymat_interdit_par_l_espace(self):
        Espace.objects.filter(pk=self.promo.pk).update(anonymat_autorise=False)

        reponse = self.repondre(self.sarah, anonyme='on')

        self.assertIn('anonyme', reponse.context['form'].errors)
        self.assertFalse(self.sujet.reponses.exists())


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

    def test_api_cree_une_reponse_avec_le_compte_et_le_sujet_courants(self):
        self.client.force_login(self.b)

        response = self.client.post(
            reverse('forum:api_reponses', kwargs={'pk': self.sujet.pk}),
            {'contenu': 'Réponse par API'},
        )

        reponse = Reponse.objects.get()
        self.assertEqual(response.status_code, 201)
        self.assertEqual((reponse.auteur, reponse.sujet), (self.b, self.sujet))
        self.assertEqual(reponse.contenu, 'Réponse par API')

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
            reverse('forum:fil'),
            {
                'espace': self.espace.pk,
                'titre': 'Nouveau sujet',
                'contenu': 'Voici les détails',
                'anonyme': False,
            },
        )
        sujet = Sujet.objects.get(titre='Nouveau sujet')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, sujet.get_absolute_url())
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
            reverse('forum:fil'),
            {
                'espace': autre_espace.pk,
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

class VotesTests(TestCase):
    """Voter pour un sujet ou une réponse : une voix par personne."""

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.sujet = Sujet.objects.get(titre__startswith='Complexité')   # de Lucas
        cls.reponse = cls.sujet.reponses.get()                          # de Sarah

    def voter(self, qui, publication):
        self.client.force_login(qui)
        return self.client.post(reverse('forum:voter', args=[publication.pk]))

    def test_un_clic_pose_le_vote_un_second_le_retire(self):
        self.assertEqual(self.voter(self.lucas, self.reponse).json(),
                         {'score': 1, 'a_vote': True})
        self.assertEqual(self.voter(self.lucas, self.reponse).json(),
                         {'score': 0, 'a_vote': False})
        self.assertFalse(Vote.objects.exists())

    def test_la_page_se_souvient_de_mon_vote(self):
        self.voter(self.sarah, self.sujet)
        bouton = f'data-voter="{reverse("forum:voter", args=[self.sujet.pk])}"'

        for adresse in (self.sujet.get_absolute_url(), reverse('forum:fil')):
            with self.subTest(page=adresse):
                self.client.force_login(self.sarah)
                page = self.client.get(adresse)
                self.assertContains(page, bouton)
                self.assertContains(page, 'aria-pressed="true"', count=1)

                self.client.force_login(self.lucas)     # son propre sujet
                page = self.client.get(adresse)
                self.assertNotContains(page, 'aria-pressed="true"')
                self.assertContains(page, 'disabled title="On ne vote pas pour soi"')

    def test_le_rafraichissement_donne_l_etat_du_vote(self):
        self.voter(self.lucas, self.reponse)

        donnees = self.client.get(
            reverse('forum:reponses', args=[self.sujet.pk])).json()['reponses'][0]

        self.assertEqual(
            (donnees['score'], donnees['a_vote'], donnees['mienne']), (1, True, False))

    def test_votes_refuses(self):
        ailleurs = Sujet.objects.create(
            espace=Espace.objects.get(slug='ensisa-2a-ir'), auteur=self.lucas,
            titre='Sujet des 2A', contenu='x')
        self.assertEqual(self.voter(self.lucas, self.sujet).status_code, 403)
        self.assertEqual(self.voter(self.sarah, ailleurs).status_code, 404)
        self.reponse.retirer()
        self.assertEqual(self.voter(self.lucas, self.reponse).status_code, 404)
        self.client.logout()
        reponse = self.client.post(reverse('forum:voter', args=[self.sujet.pk]))
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(Vote.objects.exists())
