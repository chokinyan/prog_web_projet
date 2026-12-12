"""Petits bugs corrigés : connexion, comptes créés dans /admin/, pages d'erreur."""
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur


class ConnexionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.etudiant = Utilisateur.objects.create_user(
            'lucas@uha.fr', 'MotDePasse!2026', statut=Utilisateur.Statut.ACTIF)

    def connecter(self, suite):
        return self.client.post(reverse('comptes:connexion_mot_de_passe'), {
            'username': 'lucas@uha.fr', 'password': 'MotDePasse!2026', 'next': suite})

    def test_la_page_demandee_est_gardee_pendant_la_connexion(self):
        choix = self.client.get(reverse('comptes:connexion') + '?next=/notifications/')
        self.assertContains(choix, 'mot-de-passe/?next=/notifications/')
        formulaire = self.client.get(
            reverse('comptes:connexion_mot_de_passe') + '?next=/notifications/')
        self.assertContains(formulaire, 'name="next" value="/notifications/"')
        self.assertRedirects(self.connecter('/notifications/'), '/notifications/')

    def test_jamais_de_redirection_vers_un_autre_site(self):
        self.assertRedirects(self.connecter('https://exemple.test/'), reverse('forum:fil'))


class AdminDjangoTests(TestCase):
    def test_un_compte_cree_dans_l_admin_est_actif(self):
        admin = Utilisateur.objects.create_superuser('admin@uha.fr', 'MotDePasse!2026')
        self.client.force_login(admin)
        page = reverse('admin:comptes_utilisateur_add')
        self.assertContains(self.client.get(page), '<option value="actif" selected>')
        self.client.post(page, {
            'email': 'nouveau@uha.fr', 'first_name': 'Nina', 'last_name': 'Klein',
            'statut': 'actif', 'usable_password': 'true',
            'password1': 'Cahier!Promo2026', 'password2': 'Cahier!Promo2026'})
        compte = Utilisateur.objects.get(email='nouveau@uha.fr')
        self.assertTrue(compte.is_active)


@override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
class PagesErreurTests(TestCase):
    def test_adresse_inconnue(self):
        reponse = self.client.get('/nimporte/quoi/')
        self.assertContains(reponse, 'Page introuvable', status_code=404)

    def test_acces_refuse(self):
        self.client.force_login(Utilisateur.objects.create_user(
            'lucas@uha.fr', 'MotDePasse!2026', statut=Utilisateur.Statut.ACTIF))
        reponse = self.client.get('/moderation/')
        self.assertContains(reponse, 'Accès refusé', status_code=403)

    def test_erreur_du_serveur(self):
        from forum.views import err500

        reponse = err500(None)
        self.assertEqual(reponse.status_code, 500)
        self.assertIn('Erreur du serveur', reponse.content.decode())
