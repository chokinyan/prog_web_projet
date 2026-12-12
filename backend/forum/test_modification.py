"""Modifier et supprimer ses sujets et ses réponses."""
from django.core.management import call_command
from django.test import TestCase

from comptes.models import Utilisateur
from moderation.models import Signalement

from .models import Notification, Reponse, Sujet


class ModificationTests(TestCase):
    """Lucas a écrit le sujet « Complexité », Sarah la meilleure réponse."""

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.sujet = Sujet.objects.get(titre__startswith='Complexité')
        cls.reponse = cls.sujet.reponses.get()

    def modifier(self, qui, publication, **champs):
        self.client.force_login(qui)
        return self.client.post(f'/publications/{publication.pk}/modifier/', champs)

    def supprimer(self, qui, publication):
        self.client.force_login(qui)
        return self.client.post(f'/publications/{publication.pk}/supprimer/')

    def test_modifier_son_sujet(self):
        reponse = self.modifier(self.lucas, self.sujet, titre='Nouveau titre',
                                contenu='Nouveau texte', cours='')
        self.assertRedirects(reponse, self.sujet.get_absolute_url())
        self.sujet.refresh_from_db()
        self.assertEqual((self.sujet.titre, self.sujet.contenu),
                         ('Nouveau titre', 'Nouveau texte'))
        self.assertIsNotNone(self.sujet.edite_le)
        self.assertContains(self.client.get(self.sujet.get_absolute_url()), 'modifié')

    def test_enregistrer_sans_changement_n_affiche_pas_modifie(self):
        self.modifier(self.sarah, self.reponse, contenu=self.reponse.contenu)
        self.reponse.refresh_from_db()
        self.assertIsNone(self.reponse.edite_le)

    def test_modifier_sa_reponse(self):
        reponse = self.modifier(self.sarah, self.reponse, contenu='Corrigé')
        self.assertEqual(
            reponse.url, f'{self.sujet.get_absolute_url()}#reponse-{self.reponse.pk}')
        self.reponse.refresh_from_db()
        self.assertEqual(self.reponse.contenu, 'Corrigé')

    def test_texte_vide_refuse(self):
        ancien = self.reponse.contenu
        reponse = self.modifier(self.sarah, self.reponse, contenu='  ')
        self.assertEqual(reponse.status_code, 200)
        self.reponse.refresh_from_db()
        self.assertEqual(self.reponse.contenu, ancien)

    def test_seul_l_auteur_modifie_ou_supprime(self):
        for adresse in ('modifier', 'supprimer'):
            self.client.force_login(self.sarah)
            reponse = self.client.post(f'/publications/{self.sujet.pk}/{adresse}/',
                                       {'titre': 'x', 'contenu': 'x'})
            self.assertEqual(reponse.status_code, 403)
        self.sujet.refresh_from_db()
        self.assertIsNone(self.sujet.supprime_le)
        self.assertNotEqual(self.sujet.titre, 'x')

    def test_visiteur_renvoye_a_la_connexion(self):
        reponse = self.client.get(f'/publications/{self.sujet.pk}/modifier/')
        self.assertEqual(reponse.status_code, 302)
        self.assertIn('/connexion/', reponse.url)

    def test_sujet_verrouille(self):
        Sujet.objects.filter(pk=self.sujet.pk).update(verrouille=True)
        self.assertEqual(self.supprimer(self.lucas, self.sujet).status_code, 403)

    def test_supprimer_ne_se_fait_pas_en_get(self):
        self.client.force_login(self.lucas)
        reponse = self.client.get(f'/publications/{self.sujet.pk}/supprimer/')
        self.assertEqual(reponse.status_code, 405)

    def test_supprimer_son_sujet(self):
        reponse = self.supprimer(self.lucas, self.sujet)
        self.assertRedirects(reponse, self.sujet.espace.get_absolute_url())
        # Caché, mais toujours dans la base.
        self.sujet.refresh_from_db()
        self.assertIsNotNone(self.sujet.supprime_le)
        self.assertEqual(
            self.client.get(self.sujet.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get('/fil/'), self.sujet.titre)
        # Une seconde fois : il n'existe plus.
        self.assertEqual(self.supprimer(self.lucas, self.sujet).status_code, 404)

    def test_supprimer_la_meilleure_reponse_rouvre_le_sujet(self):
        Notification.prevenir(Reponse.objects.get(pk=self.reponse.pk))
        self.supprimer(self.sarah, self.reponse)
        self.sujet.refresh_from_db()
        self.assertEqual((self.sujet.statut, self.sujet.meilleure_reponse),
                         ('ouvert', None))
        self.assertNotContains(self.client.get(self.sujet.get_absolute_url()),
                               self.reponse.contenu)
        self.assertFalse(Notification.objects.visibles_par(self.lucas).exists())

    def test_message_signale_non_modifiable_mais_supprimable(self):
        Signalement.objects.create(publication=self.reponse, emetteur=self.lucas,
                                   motif='spam')
        ancien = self.reponse.contenu
        self.modifier(self.sarah, self.reponse, contenu='Effacé')
        self.reponse.refresh_from_db()
        self.assertEqual(self.reponse.contenu, ancien)
        self.supprimer(self.sarah, self.reponse)
        self.reponse.refresh_from_db()
        self.assertIsNotNone(self.reponse.supprime_le)

    def test_boutons_sur_ses_messages_seulement(self):
        self.client.force_login(self.sarah)
        page = self.client.get(self.sujet.get_absolute_url())
        self.assertContains(page, f'/publications/{self.reponse.pk}/modifier/')
        self.assertNotContains(page, f'/publications/{self.sujet.pk}/modifier/')

    def test_rafraichissement_donne_le_lien_a_l_auteur(self):
        adresse = f'{self.sujet.get_absolute_url()}reponses/'
        self.client.force_login(self.sarah)
        self.assertEqual(self.client.get(adresse).json()['reponses'][0]['modifier'],
                         f'/publications/{self.reponse.pk}/modifier/')
        self.client.force_login(self.lucas)
        self.assertEqual(self.client.get(adresse).json()['reponses'][0]['modifier'], '')

    def test_reponse_anonyme_reste_anonyme_apres_modification(self):
        Reponse.objects.filter(pk=self.reponse.pk).update(anonyme=True)
        self.modifier(self.sarah, self.reponse, contenu='Toujours caché')
        self.client.force_login(self.lucas)
        page = self.client.get(self.sujet.get_absolute_url())
        self.assertContains(page, 'Étudiant anonyme')
        self.reponse.refresh_from_db()
        self.assertTrue(self.reponse.anonyme)
