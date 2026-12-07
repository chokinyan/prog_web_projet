"""Tests de la modération."""
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from forum.models import Adhesion, Espace, Reponse, Sujet

from .models import EntreeAudit, Signalement

Utilisateur = get_user_model()
PAGES = ['tableau', 'utilisateurs', 'signalements', 'journal']


class BaseModeration(TestCase):
    """Deux espaces, quelques comptes et une réponse anonyme à signaler."""

    @classmethod
    def setUpTestData(cls):
        cls.espace = Espace.objects.create(nom='1A IR', slug='1a-ir', type=Espace.Type.PROMO)
        autre = Espace.objects.create(nom='2A IR', slug='2a-ir', type=Espace.Type.PROMO)
        cls.auteur = cls.creer('lucas', 'Lucas', cls.espace)
        cls.temoin = cls.creer('emma', 'Emma', cls.espace)
        cls.moderation = cls.creer('sarah', 'Sarah', cls.espace, Adhesion.Role.MODERATEUR)
        cls.ailleurs = cls.creer('hugo', 'Hugo', autre, Adhesion.Role.MODERATEUR)
        cls.admin = Utilisateur.objects.create_superuser('admin@uha.fr', 'mot-de-passe-solide')
        cls.sujet = Sujet.objects.create(espace=cls.espace, auteur=cls.temoin,
                                         titre='Parcours', contenu='Question')
        cls.reponse = Reponse.objects.create(sujet=cls.sujet, auteur=cls.auteur,
                                             contenu='Voici le devoir', anonyme=True)

    @staticmethod
    def creer(nom, prenom, espace, role=Adhesion.Role.MEMBRE):
        compte = Utilisateur.objects.create_user(
            f'{nom}@uha.fr', 'mot-de-passe-solide', first_name=prenom,
            last_name=nom.upper(), statut=Utilisateur.Statut.ACTIF)
        Adhesion.objects.create(utilisateur=compte, espace=espace, role_espace=role)
        return compte

    def signaler(self):
        return Signalement.objects.create(publication=self.reponse, emetteur=self.temoin,
                                          motif=Signalement.Motif.CORRIGE)

    def decider(self, qui, decision):
        self.client.force_login(qui)
        return self.client.post(reverse('moderation:decision', args=[self.reponse.pk]),
                                {'decision': decision})


class SignalerTests(BaseModeration):
    def envoyer(self, qui, motif='spam'):
        self.client.force_login(qui)
        return self.client.post(reverse('moderation:signaler', args=[self.reponse.pk]),
                                {'motif': motif})

    def test_un_seul_signalement_par_personne(self):
        self.envoyer(self.temoin)
        self.envoyer(self.temoin)
        self.assertEqual(Signalement.objects.count(), 1)

    def test_motif_inconnu_refuse(self):
        self.envoyer(self.temoin, motif='nimporte')
        self.assertFalse(Signalement.objects.exists())

    def test_non_membre_interdit(self):
        self.assertEqual(self.envoyer(self.ailleurs).status_code, 403)


class DroitsTests(BaseModeration):
    def test_etudiant_interdit_partout(self):
        self.client.force_login(self.temoin)
        for nom in PAGES:
            with self.subTest(page=nom):
                self.assertEqual(self.client.get(reverse(f'moderation:{nom}')).status_code, 403)

    def test_moderation_sans_acces_aux_pages_admin(self):
        self.client.force_login(self.moderation)
        self.assertEqual(self.client.get(reverse('moderation:tableau')).status_code, 403)
        self.assertEqual(self.client.get(reverse('moderation:signalements')).status_code, 200)

    def test_pages_admin_s_affichent(self):
        self.signaler()
        self.client.force_login(self.admin)
        for nom in PAGES:
            with self.subTest(page=nom):
                self.assertEqual(self.client.get(reverse(f'moderation:{nom}')).status_code, 200)


class AnonymatTests(BaseModeration):
    def setUp(self):
        self.signaler()

    def test_vrai_nom_cache_a_la_moderation_d_espace(self):
        self.client.force_login(self.moderation)
        reponse = self.client.get(reverse('moderation:signalements'))
        self.assertContains(reponse, 'Voici le devoir')
        self.assertNotContains(reponse, 'LUCAS')
        self.assertNotContains(reponse, 'lucas@uha.fr')
        self.assertFalse(EntreeAudit.objects.exists())

    def test_consultation_par_un_admin_tracee(self):
        self.client.force_login(self.admin)
        reponse = self.client.get(reverse('moderation:signalements'))
        self.assertContains(reponse, 'lucas@uha.fr')
        self.assertTrue(EntreeAudit.objects.filter(
            action=EntreeAudit.Action.IDENTITE_CONSULTEE).exists())

    def test_autre_espace_ne_voit_rien(self):
        self.client.force_login(self.ailleurs)
        reponse = self.client.get(f"{reverse('moderation:signalements')}?p={self.reponse.pk}")
        self.assertNotContains(reponse, 'Voici le devoir')


class DecisionTests(BaseModeration):
    def setUp(self):
        self.signalement = self.signaler()

    def test_retirer_clot_et_trace(self):
        self.decider(self.moderation, 'retire')
        self.reponse.refresh_from_db()
        self.signalement.refresh_from_db()
        self.assertIsNotNone(self.reponse.supprime_le)
        self.assertEqual(self.signalement.statut, Signalement.Statut.TRAITE)
        self.assertEqual(self.signalement.traite_par, self.moderation)
        self.assertTrue(EntreeAudit.objects.filter(action='retrait').exists())

    def test_avertir_envoie_un_mail(self):
        self.decider(self.moderation, 'averti')
        self.assertEqual(mail.outbox[0].to, ['lucas@uha.fr'])

    def test_suspension_reservee_aux_admins(self):
        self.assertEqual(self.decider(self.moderation, 'suspendu').status_code, 403)
        self.signalement.refresh_from_db()
        self.assertEqual(self.signalement.statut, Signalement.Statut.OUVERT)
        self.decider(self.admin, 'suspendu')
        self.auteur.refresh_from_db()
        self.assertTrue(self.auteur.est_suspendu)

    def test_autre_espace_interdit(self):
        self.assertEqual(self.decider(self.ailleurs, 'retire').status_code, 403)

    def test_decision_non_rejouable(self):
        self.decider(self.admin, 'classe')
        self.decider(self.admin, 'retire')
        self.reponse.refresh_from_db()
        self.assertIsNone(self.reponse.supprime_le)


class ComptesTests(BaseModeration):
    def setUp(self):
        self.client.force_login(self.admin)

    def test_valider_une_inscription(self):
        compte = Utilisateur.objects.create_user('lea@uha.fr', 'mot-de-passe-solide')
        self.client.post(reverse('moderation:valider_inscriptions'),
                         {'ids': [str(compte.pk), 'abc']})
        compte.refresh_from_db()
        self.assertEqual(compte.statut, Utilisateur.Statut.ACTIF)
        self.assertTrue(compte.is_active)

    def test_suspendre_puis_reactiver(self):
        url = reverse('moderation:statut_compte', args=[self.auteur.pk])
        self.client.post(url, {'action': 'suspendre'})
        self.auteur.refresh_from_db()
        self.assertTrue(self.auteur.est_suspendu)
        self.client.post(url, {'action': 'reactiver'})
        self.auteur.refresh_from_db()
        self.assertEqual(self.auteur.statut, Utilisateur.Statut.ACTIF)

    def test_export_csv_neutralise_les_formules(self):
        self.creer('formule', '=1+1', self.espace)
        reponse = self.client.get(f"{reverse('moderation:utilisateurs')}?format=csv")
        self.assertIn("'=1+1", reponse.content.decode('utf-8-sig'))
