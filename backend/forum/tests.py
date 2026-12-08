from django.core.management import call_command
from django.test import TestCase

from .models import Espace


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
