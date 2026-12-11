"""Valider les inscriptions, suspendre, tableau de bord."""
from django.contrib.messages import get_messages
from django.core.management import call_command
from django.test import TestCase

from comptes.models import Utilisateur

from .models import EntreeAudit


class AdministrationTests(TestCase):
    """Lucas est étudiant, Sarah modère, ``admin`` est administrateur."""

    ACTION = '/moderation/comptes/'
    UTILISATEURS = '/moderation/utilisateurs/'

    @classmethod
    def setUpTestData(cls):
        call_command('donnees_demo', verbosity=0)
        cls.lucas = Utilisateur.objects.get(email='lucas.martin@uha.fr')
        cls.sarah = Utilisateur.objects.get(email='sarah.bernard@uha.fr')
        cls.admin = Utilisateur.objects.create_superuser('admin@uha.fr', 'MotDePasse!2026')
        cls.nina = Utilisateur.objects.create_user(
            'nina.klein@uha.fr', 'MotDePasse!2026',
            first_name='Nina', last_name='Klein')      # en attente

    def agir(self, action, *comptes, qui=None, **champs):
        self.client.force_login(qui or self.admin)
        return self.client.post(
            self.ACTION,
            {'action': action, 'compte': [c.pk for c in comptes], **champs})

    def messages_de(self, reponse):
        return [str(m) for m in get_messages(reponse.wsgi_request)]

    def journal(self):
        return list(EntreeAudit.objects.values_list('action', 'cible_id'))

    def test_pages_reservees_a_l_administrateur(self):
        for adresse in ('/moderation/', self.UTILISATEURS):
            self.client.logout()
            self.assertEqual(self.client.get(adresse).status_code, 302)
            self.client.force_login(self.sarah)         # modératrice
            self.assertEqual(self.client.get(adresse).status_code, 403)
            self.client.force_login(self.admin)
            self.assertEqual(self.client.get(adresse).status_code, 200)

    def test_un_moderateur_ne_touche_pas_aux_comptes(self):
        reponse = self.agir('valider', self.nina, qui=self.sarah)
        self.assertEqual(reponse.status_code, 403)
        self.nina.refresh_from_db()
        self.assertEqual(self.nina.statut, Utilisateur.Statut.EN_ATTENTE)

    def test_valider_permet_de_se_connecter(self):
        self.agir('valider', self.nina)
        self.nina.refresh_from_db()
        self.assertEqual(self.nina.statut, Utilisateur.Statut.ACTIF)
        self.client.logout()
        self.assertTrue(self.client.login(
            username='nina.klein@uha.fr', password='MotDePasse!2026'))
        self.assertIn(('validation', self.nina.pk), self.journal())

    def test_valider_plusieurs_comptes(self):
        autre = Utilisateur.objects.create_user('paul.weber@uha.fr', 'MotDePasse!2026')
        self.agir('valider', self.nina, autre)
        self.assertFalse(
            Utilisateur.objects.filter(statut=Utilisateur.Statut.EN_ATTENTE).exists())

    def test_refuser_supprime_seulement_une_demande(self):
        numero = self.nina.pk
        self.agir('refuser', self.nina)
        self.assertFalse(Utilisateur.objects.filter(pk=numero).exists())
        self.assertIn(('refus', numero), self.journal())

        reponse = self.agir('refuser', self.lucas)       # compte déjà actif
        self.assertTrue(Utilisateur.objects.filter(pk=self.lucas.pk).exists())
        self.assertIn("n'est plus en attente", self.messages_de(reponse)[-1])

    def test_suspendre_puis_reactiver(self):
        self.agir('suspendre', self.lucas)
        self.lucas.refresh_from_db()
        self.assertTrue(self.lucas.est_suspendu)

        self.agir('reactiver', self.lucas)
        self.lucas.refresh_from_db()
        self.assertEqual(self.lucas.statut, Utilisateur.Statut.ACTIF)
        self.assertIsNone(self.lucas.suspendu_jusqu_au)
        actions = [action for action, _ in self.journal()]
        self.assertCountEqual(actions, ['suspension', 'reactivation'])

    def test_on_ne_suspend_ni_un_admin_ni_une_demande(self):
        self.agir('suspendre', self.admin, self.nina)
        self.admin.refresh_from_db()
        self.nina.refresh_from_db()
        self.assertEqual(self.admin.statut, Utilisateur.Statut.ACTIF)
        self.assertEqual(self.nina.statut, Utilisateur.Statut.EN_ATTENTE)
        self.assertEqual(self.journal(), [])

    def test_action_en_post_seulement_et_connue(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.ACTION).status_code, 405)
        reponse = self.agir('supprimer', self.lucas)
        self.assertEqual(self.messages_de(reponse), ['Action inconnue.'])
        reponse = self.agir('valider')
        self.assertIn('Aucun compte choisi.', self.messages_de(reponse))

    def test_retour_sur_ce_site_uniquement(self):
        reponse = self.agir('valider', self.nina, retour='/moderation/?x=1')
        self.assertEqual(reponse.url, '/moderation/?x=1')
        reponse = self.agir('valider', self.nina, retour='https://ailleurs.example/')
        self.assertEqual(reponse.url, self.UTILISATEURS)

    def test_tableau_de_bord_compte_la_base(self):
        self.client.force_login(self.admin)
        reponse = self.client.get('/moderation/')
        contexte = reponse.context
        self.assertEqual(contexte['nb_attente'], 1)
        self.assertEqual(
            contexte['nb_inscrits'],
            Utilisateur.objects.filter(role_global='etudiant').count() - 1)
        self.assertContains(reponse, 'nina.klein@uha.fr')
        self.assertNotContains(reponse, '412')

    def test_recherche_et_onglets(self):
        self.client.force_login(self.admin)

        def adresses(**parametres):
            reponse = self.client.get(self.UTILISATEURS, parametres)
            return {c.email for c in reponse.context['comptes']}

        self.assertEqual(adresses(q='martin lucas'), {'lucas.martin@uha.fr'})
        self.assertEqual(adresses(statut='attente'), {'nina.klein@uha.fr'})
        self.assertEqual(adresses(statut='moderateur'), {'sarah.bernard@uha.fr'})
        self.assertEqual(adresses(statut='suspendu'), set())
        self.agir('suspendre', self.lucas)
        self.assertEqual(adresses(statut='suspendu'), {'lucas.martin@uha.fr'})

    def test_liste_paginee(self):
        for numero in range(25):
            Utilisateur.objects.create_user(f'e{numero}@uha.fr')
        self.client.force_login(self.admin)
        page = self.client.get(self.UTILISATEURS, {'page': 2})
        self.assertEqual(page.context['paginator'].num_pages, 2)

    def test_lien_administration_dans_la_marge(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get('/fil/'), 'href="/moderation/"')
        self.client.force_login(self.lucas)
        self.assertNotContains(self.client.get('/fil/'), 'href="/moderation/"')
