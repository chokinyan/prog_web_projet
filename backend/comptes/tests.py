from django.test import Client, TestCase, override_settings
from django.urls import reverse

from forum.models import Adhesion, Espace
from .models import Utilisateur


class UtilisateurGenreTests(TestCase):
    def test_genre_peut_etre_vide(self):
        utilisateur = Utilisateur(email='test@uha.fr')

        self.assertEqual(utilisateur.genre, '')

    def test_genre_est_restreint_aux_choices(self):
        utilisateur = Utilisateur(email='test@uha.fr', genre=Utilisateur.Genre.AUTRE)

        self.assertEqual(utilisateur.genre, 'autre')


@override_settings(AGORA_DOMAINES_PAR_DEFAUT=['uha.fr'])
class InscriptionViewTests(TestCase):
    def setUp(self):
        self.espace = Espace.objects.create(
            nom='ENSISA · 1A IR',
            slug='ensisa-1a-ir',
            type=Espace.Type.PROMO,
        )
        self.donnees = {
            'first_name': 'Camille',
            'last_name': 'Martin',
            'email': 'camille.martin@uha.fr',
            'genre': Utilisateur.Genre.NON_RENSEIGNE,
            'espace': self.espace.pk,
            'password1': 'UnMotDePasse!2026',
            'password2': 'UnMotDePasse!2026',
            'charte': 'on',
        }

    def test_envoi_cree_un_compte_en_attente_et_une_adhesion(self):
        response = self.client.post(
            reverse('comptes:inscription'), self.donnees, follow=True
        )

        self.assertRedirects(response, reverse('comptes:connexion'))
        self.assertContains(response, 'Demande envoyée !')
        utilisateur = Utilisateur.objects.get(email='camille.martin@uha.fr')
        self.assertEqual(utilisateur.statut, Utilisateur.Statut.EN_ATTENTE)
        self.assertFalse(utilisateur.is_active)
        self.assertTrue(utilisateur.check_password(self.donnees['password1']))
        self.assertTrue(
            Adhesion.objects.filter(utilisateur=utilisateur, espace=self.espace).exists()
        )

    def test_adresse_non_autorisee_ne_cree_pas_de_compte(self):
        self.donnees['email'] = 'camille@example.com'

        response = self.client.post(reverse('comptes:inscription'), self.donnees)

        self.assertEqual(response.status_code, 200)
        self.assertIn('email', response.context['form'].errors)
        self.assertFalse(Utilisateur.objects.exists())

    def test_mot_de_passe_trop_proche_de_l_adresse_refuse(self):
        self.donnees['password1'] = self.donnees['password2'] = 'camille.martin'

        response = self.client.post(reverse('comptes:inscription'), self.donnees)

        self.assertEqual(response.status_code, 200)
        self.assertIn('password1', response.context['form'].errors)
        self.assertFalse(Utilisateur.objects.exists())


class ConnexionViewTests(TestCase):
    def setUp(self):
        self.url = reverse('comptes:connexion_mot_de_passe')
        self.mot_de_passe = 'MotDePasse!2026'

    def test_page_connexion_conduit_au_formulaire_utilisable(self):
        response = self.client.get(reverse('comptes:connexion'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'href="{self.url}"')
        self.assertNotContains(response, 'href="/fil/"')

    def test_page_cible_affiche_le_formulaire_meme_si_deja_connecte(self):
        utilisateur = Utilisateur.objects.create_user(
            'deja-connecte@uha.fr',
            self.mot_de_passe,
            statut=Utilisateur.Statut.ACTIF,
        )
        self.client.force_login(utilisateur)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Entrer dans le cahier')
        self.assertContains(response, 'name="username"')

    def connecter(self, email, password=None):
        return self.client.post(self.url, {
            'username': email,
            'password': password or self.mot_de_passe,
        })

    def test_utilisateur_inexistant_ne_peut_pas_se_connecter(self):
        response = self.connecter('inconnu@uha.fr')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Adresse e-mail ou mot de passe incorrect.')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_compte_en_attente_affiche_un_message_et_refuse_la_connexion(self):
        Utilisateur.objects.create_user('attente@uha.fr', self.mot_de_passe)

        reponse_mauvais_mot_de_passe = self.connecter(
            'attente@uha.fr', 'mauvais-mot-de-passe'
        )
        self.assertContains(
            reponse_mauvais_mot_de_passe,
            'Adresse e-mail ou mot de passe incorrect.',
        )
        self.assertNotContains(
            reponse_mauvais_mot_de_passe,
            'Validation du compte en attente',
        )

        response = self.connecter('attente@uha.fr')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Validation du compte en attente')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_compte_actif_ouvre_une_session_et_redirige_vers_fil(self):
        Utilisateur.objects.create_user(
            'actif@uha.fr',
            self.mot_de_passe,
            statut=Utilisateur.Statut.ACTIF,
        )

        response = self.connecter('actif@uha.fr')

        self.assertRedirects(response, reverse('forum:fil'))
        self.assertIn('_auth_user_id', self.client.session)

<<<<<<< HEAD
    def test_admin_actif_peut_se_connecter_avec_une_adresse_hors_uha(self):
        Utilisateur.objects.create_user(
            'admin@example.com',
            self.mot_de_passe,
            role_global=Utilisateur.Role.ADMIN,
            statut=Utilisateur.Statut.ACTIF,
        )

        response = self.connecter('admin@example.com')

        self.assertRedirects(response, reverse('forum:fil'))
        self.assertIn('_auth_user_id', self.client.session)
=======

class DeconnexionTests(TestCase):
    def setUp(self):
        utilisateur = Utilisateur.objects.create_user(
            'actif@uha.fr', 'MotDePasse!2026', statut=Utilisateur.Statut.ACTIF)
        self.client.force_login(utilisateur)
        self.url = reverse('comptes:deconnexion')

    def test_le_fil_propose_le_bouton_avec_jeton_csrf(self):
        response = self.client.get(reverse('forum:fil'))

        self.assertContains(response, f'method="post" action="{self.url}"')
        self.assertContains(response, 'csrfmiddlewaretoken')
        self.assertContains(response, 'Se déconnecter')

    def test_post_ferme_la_session_et_redirige_vers_la_connexion(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, reverse('comptes:connexion'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_get_ne_deconnecte_pas(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_post_sans_jeton_csrf_refuse(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(Utilisateur.objects.get(email='actif@uha.fr'))

        response = client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertIn('_auth_user_id', client.session)
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
