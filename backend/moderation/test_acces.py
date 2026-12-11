"""Qui peut ouvrir les pages d'administration ?

Les adresses sont écrites en dur : elles restent les mêmes quand les noms
d'URL changent.
"""
from django.test import TestCase
from django.urls import reverse

from comptes.models import Utilisateur
from forum.models import Adhesion, Espace, Sujet

from .models import Signalement

PAGES = ['/moderation/', '/moderation/utilisateurs/', '/moderation/signalements/']


class AccesAdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.etudiant = Utilisateur.objects.create_user(
            'lucas@uha.fr', 'MotDePasse!2026', statut=Utilisateur.Statut.ACTIF)
        cls.admin = Utilisateur.objects.create_superuser('admin@uha.fr', 'MotDePasse!2026')

    def test_visiteur_anonyme_redirige_vers_la_connexion(self):
        for url in PAGES:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url),
                                     f"{reverse('comptes:connexion')}?next={url}")

    def test_etudiant_interdit(self):
        self.client.force_login(self.etudiant)
        for url in PAGES:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_administrateur_autorise(self):
        self.client.force_login(self.admin)
        for url in PAGES:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_etudiant_membre_peut_toujours_signaler(self):
        """La restriction des pages ne doit pas toucher au signalement."""
        espace = Espace.objects.create(nom='1A IR', slug='1a-ir', type=Espace.Type.PROMO)
        Adhesion.objects.create(utilisateur=self.etudiant, espace=espace)
        sujet = Sujet.objects.create(espace=espace, auteur=self.admin,
                                     titre='Parcours', contenu='Question')
        self.client.force_login(self.etudiant)

        self.client.post(reverse('moderation:signaler', args=[sujet.pk]), {'motif': 'spam'})

        self.assertTrue(Signalement.objects.filter(emetteur=self.etudiant).exists())
