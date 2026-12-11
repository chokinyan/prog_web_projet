"""Signaler une publication, consulter la file, décider."""
from django.core.management import call_command
from django.test import TestCase

from comptes.models import Utilisateur
from forum.models import Espace, Notification, Sujet

from .models import EntreeAudit, Signalement


class ModerationTests(TestCase):
    """Lucas est étudiant, Sarah modère la 1A, ``admin`` est administrateur."""

    FILE = '/moderation/signalements/'

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.admin = Utilisateur.objects.create_superuser('admin@uha.fr', 'MotDePasse!2026')
        cls.sujet = Sujet.objects.get(titre__startswith='Complexité')
        cls.reponse = cls.sujet.reponses.get()          # de Sarah, meilleure réponse
        cls.ailleurs = Sujet.objects.create(
            espace=Espace.objects.get(slug='ensisa-2a-ir'), auteur=cls.lucas,
            titre='Sujet des 2A', contenu='x')

    def signaler(self, qui, publication, motif='spam', **champs):
        self.client.force_login(qui)
        return self.client.post(f'/moderation/signalements/{publication.pk}/',
                                {'motif': motif, **champs})

    def decider(self, qui, publication, decision):
        self.client.force_login(qui)
        return self.client.post(f'/moderation/publications/{publication.pk}/decision/',
                                {'decision': decision})

    def actions_auditees(self):
        return set(EntreeAudit.objects.values_list('action', flat=True))

    def test_signaler_depuis_la_page_du_sujet(self):
        self.client.force_login(self.lucas)
        page = self.client.get(self.sujet.get_absolute_url())
        self.assertContains(page, f'data-action="/moderation/signalements/{self.reponse.pk}/"')

        reponse = self.signaler(self.lucas, self.reponse, detail='pas gentil')

        self.assertRedirects(reponse, self.sujet.get_absolute_url())
        signalement = Signalement.objects.get()
        self.assertEqual((signalement.publication_id, signalement.commentaire),
                         (self.reponse.pk, 'pas gentil'))

    def test_qui_peut_signaler(self):
        self.assertEqual(self.signaler(self.sarah, self.ailleurs).status_code, 403)
        self.assertEqual(self.signaler(self.admin, self.sujet).status_code, 302)
        self.signaler(self.lucas, self.sujet, motif='nimporte')
        self.assertEqual(Signalement.objects.count(), 1)

    def test_la_moderatrice_ne_voit_que_ses_espaces(self):
        self.signaler(self.lucas, self.sujet)
        self.signaler(self.admin, self.ailleurs)

        self.client.force_login(self.sarah)
        page = self.client.get(self.FILE)
        self.assertContains(page, 'Complexité')
        self.assertNotContains(page, 'Sujet des 2A')
        self.assertEqual(self.client.get('/moderation/').status_code, 403)
        self.assertEqual(self.decider(self.sarah, self.ailleurs, 'retire').status_code, 404)

        self.client.force_login(self.admin)
        self.assertContains(self.client.get(self.FILE), 'Sujet des 2A')

    def test_retirer_une_reponse(self):
        self.signaler(self.lucas, self.reponse)

        self.decider(self.sarah, self.reponse, 'retire')

        page = self.client.get(self.sujet.get_absolute_url())
        self.assertNotContains(page, 'Ton erreur vient du comptage')
        self.sujet.refresh_from_db()
        self.assertEqual((self.sujet.statut, self.sujet.meilleure_reponse), ('ouvert', None))
        signalement = Signalement.objects.get()
        self.assertEqual(
            (signalement.statut, signalement.decision, signalement.traite_par),
            ('traite', 'retire', self.sarah))
        self.assertEqual(self.actions_auditees(), {'retrait'})
        self.assertContains(self.client.get(self.FILE + '?statut=traite'), 'Retiré')

    def test_classer_ne_retire_rien_et_ne_se_decide_qu_une_fois(self):
        self.signaler(self.lucas, self.sujet)

        self.decider(self.sarah, self.sujet, 'classe')
        self.decider(self.sarah, self.sujet, 'retire')

        self.sujet.refresh_from_db()
        self.assertIsNone(self.sujet.supprime_le)
        self.assertEqual(self.actions_auditees(), {'classement'})

    def test_avertir_previent_l_auteur(self):
        self.signaler(self.admin, self.sujet)

        self.decider(self.sarah, self.sujet, 'averti')

        self.assertEqual(Notification.objects.get().destinataire, self.lucas)
        self.client.force_login(self.lucas)
        self.assertContains(self.client.get('/notifications/'), 'Avertissement de la modération')
        self.client.get(self.sujet.get_absolute_url())
        self.assertFalse(Notification.objects.non_lues().exists())

    def test_suspendre_ferme_la_session_et_bloque_la_connexion(self):
        self.signaler(self.sarah, self.sujet)
        self.assertEqual(self.decider(self.sarah, self.sujet, 'suspendu').status_code, 403)

        self.decider(self.admin, self.sujet, 'suspendu')

        self.lucas.refresh_from_db()
        self.assertTrue(self.lucas.est_suspendu)
        self.assertEqual(self.actions_auditees(), {'suspension', 'retrait'})
        self.client.force_login(self.lucas)
        self.assertRedirects(self.client.get('/fil/'), '/connexion/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_on_ne_suspend_pas_un_administrateur(self):
        sujet = Sujet.objects.create(espace=self.sujet.espace, auteur=self.admin,
                                     titre='Annonce', contenu='x')
        self.signaler(self.lucas, sujet)

        self.decider(self.admin, sujet, 'suspendu')

        self.admin.refresh_from_db()
        sujet.refresh_from_db()
        self.assertEqual((self.admin.statut, sujet.supprime_le), ('actif', None))
        self.assertEqual(Signalement.objects.get().statut, 'ouvert')

    def test_identite_d_un_anonyme(self):
        Sujet.objects.filter(pk=self.sujet.pk).update(anonyme=True)
        self.signaler(self.sarah, self.sujet)
        adresse = f'{self.FILE}?p={self.sujet.pk}'

        # La modératrice ne la voit jamais, même en forçant l'adresse.
        self.client.force_login(self.sarah)
        self.assertNotContains(self.client.get(adresse + '&identite=1'), 'lucas.martin')

        # L'administrateur la voit sur demande, et c'est noté.
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(adresse), 'lucas.martin')
        self.assertEqual(self.actions_auditees(), set())
        self.assertContains(self.client.get(adresse + '&identite=1'), 'lucas.martin')
        self.assertEqual(self.actions_auditees(), {'identite'})

    def test_le_lien_moderation_n_apparait_que_pour_la_moderation(self):
        for qui, visible in ((self.lucas, False), (self.sarah, True), (self.admin, True)):
            with self.subTest(qui=qui.email):
                self.client.force_login(qui)
                contenu = self.client.get('/fil/').content.decode()

                self.assertEqual(f'href="{self.FILE}"' in contenu, visible)
