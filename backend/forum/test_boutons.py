"""Meilleure réponse, « Suivre », compteur de vues et liens qui ne menaient nulle part."""
from django.core.management import call_command
from django.test import TestCase

from comptes.models import Utilisateur

from .models import Notification, Reponse, Sujet


class BoutonsTests(TestCase):
    """Lucas a écrit le sujet « Complexité », Sarah sa réponse validée, Inès observe."""

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.sujet = Sujet.objects.get(titre__startswith='Complexité')
        cls.reponse = cls.sujet.reponses.get()
        cls.ines = Utilisateur.objects.create_user(
            'ines.weber@uha.fr', 'MotDePasse!2026', statut=Utilisateur.Statut.ACTIF)
        cls.ines.adhesions.create(espace=cls.sujet.espace)

    def envoyer(self, qui, adresse):
        self.client.force_login(qui)
        return self.client.post(adresse)

    def meilleure(self, qui):
        return self.envoyer(qui, f'/publications/{self.reponse.pk}/meilleure/')

    def suivre(self, qui):
        return self.envoyer(qui, f'/sujets/{self.sujet.pk}/suivre/')

    def test_retirer_puis_choisir_la_meilleure_reponse(self):
        self.meilleure(self.lucas)          # elle l'est déjà : on la retire
        self.sujet.refresh_from_db()
        self.assertEqual((self.sujet.statut, self.sujet.meilleure_reponse), ('ouvert', None))
        self.meilleure(self.lucas)
        self.sujet.refresh_from_db()
        self.assertEqual(self.sujet.statut, 'resolu')
        self.assertEqual(self.sujet.meilleure_reponse.pk, self.reponse.pk)

    def test_seul_l_auteur_du_sujet_choisit(self):
        self.assertEqual(self.meilleure(self.sarah).status_code, 403)
        page = self.client.get(self.sujet.get_absolute_url())
        self.assertNotContains(page, '/meilleure/')

    def test_sujet_verrouille(self):
        Sujet.objects.filter(pk=self.sujet.pk).update(verrouille=True)
        self.assertEqual(self.meilleure(self.lucas).status_code, 403)

    def test_suivre_puis_ne_plus_suivre(self):
        self.suivre(self.ines)
        self.assertContains(self.client.get(self.sujet.get_absolute_url()), 'Suivi ✓')
        nouvelle = Reponse.objects.create(
            sujet=self.sujet, auteur=self.sarah, contenu='Encore')
        Notification.prevenir(nouvelle)
        self.assertTrue(self.ines.notifications.filter(reponse=nouvelle).exists())

        self.suivre(self.ines)
        autre = Reponse.objects.create(
            sujet=self.sujet, auteur=self.sarah, contenu='Et encore')
        Notification.prevenir(autre)
        self.assertFalse(self.ines.notifications.filter(reponse=autre).exists())

    def test_l_auteur_n_a_pas_le_bouton_suivre(self):
        self.client.force_login(self.lucas)
        page = self.client.get(self.sujet.get_absolute_url())
        self.assertNotContains(page, '/suivre/')

    def test_une_vue_par_connexion_sans_compter_l_auteur(self):
        def vues_apres_visite(qui):
            self.client.force_login(qui)
            self.client.get(self.sujet.get_absolute_url())
            self.client.get(self.sujet.get_absolute_url())
            return Sujet.objects.get(pk=self.sujet.pk).nb_vues

        depart = self.sujet.nb_vues
        self.assertEqual(vues_apres_visite(self.lucas), depart)
        self.assertEqual(vues_apres_visite(self.ines), depart + 1)
        self.client.logout()
        self.assertEqual(vues_apres_visite(self.sarah), depart + 2)

    def test_le_message_s_affiche_sur_la_page_d_arrivee_une_seule_fois(self):
        self.client.force_login(self.lucas)
        fil = self.client.post(
            f'/publications/{self.sujet.pk}/supprimer/', follow=True)
        self.assertContains(fil, 'data-annonce', count=1)
        self.assertContains(fil, 'Sujet supprimé.', count=1)
        self.assertNotContains(self.client.get('/notifications/'), 'Sujet supprimé.')

    def test_plus_aucun_lien_mort(self):
        pages = ['/', '/connexion/', '/connexion/mot-de-passe/', '/inscription/',
                 '/informations/']
        for adresse in pages:
            with self.subTest(page=adresse):
                self.assertNotContains(self.client.get(adresse), 'href="#"')
        self.client.force_login(self.lucas)
        for adresse in ['/fil/', self.sujet.get_absolute_url(), '/notifications/',
                        f'/publications/{self.sujet.pk}/modifier/']:
            with self.subTest(page=adresse):
                page = self.client.get(adresse)
                self.assertNotContains(page, 'href="#"')
                self.assertContains(page, 'id="dialogue-compte"')

    def test_ecrire_depuis_une_autre_page_ouvre_la_fenetre(self):
        self.client.force_login(self.lucas)
        # Avec le « > » : un commentaire HTML de la page cite aussi cet attribut.
        attribut = 'data-ouvre-au-chargement>'
        self.assertNotContains(self.client.get('/fil/'), attribut)
        self.assertContains(self.client.get('/fil/?ecrire=1'), attribut)
