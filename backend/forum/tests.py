from django.conf import settings
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur
from .models import Espace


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
        response = self.client.get(reverse('forum:fil'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-liste-sujets')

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
        self.assertContains(response, 'camille.martin@uha.fr')
        self.assertContains(response, 'cam')
        self.assertContains(response, 'Actif')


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
