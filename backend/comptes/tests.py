from django.test import TestCase

from .models import Utilisateur


class UtilisateurGenreTests(TestCase):
    def test_genre_peut_etre_vide(self):
        utilisateur = Utilisateur(email='test@uha.fr')

        self.assertEqual(utilisateur.genre, '')

    def test_genre_est_restreint_aux_choices(self):
        utilisateur = Utilisateur(email='test@uha.fr', genre=Utilisateur.Genre.AUTRE)

        self.assertEqual(utilisateur.genre, 'autre')
