from django.conf import settings
from django.test import TestCase, override_settings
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


@override_settings(
    AGORA_DOMAINES_PAR_DEFAUT=['uha.fr'],
    STORAGES={
        **settings.STORAGES,
        'staticfiles': {
            'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
        },
    },
)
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
