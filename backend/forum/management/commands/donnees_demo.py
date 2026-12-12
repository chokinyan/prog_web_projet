# forum/management/commands/donnees_demo.py
"""python manage.py donnees_demo : remplit la base avec les données de la maquette."""

from comptes.models import DomaineMail, Etablissement, Utilisateur
from django.core.management.base import BaseCommand
from django.db import transaction
from forum.models import Adhesion, Cours, Espace, Reponse, Sujet


class Command(BaseCommand):
    """Commande « donnees_demo » ; on peut la relancer sans doublon."""
    help = "Crée un établissement, des espaces, des utilisateurs et des sujets de démonstration."

    @transaction.atomic
    def handle(self, *args, **options):
        """Crée ce qui manque : établissement, espaces, comptes, sujets."""
        ensisa, _ = Etablissement.objects.get_or_create(
            uai="0681166Y",
            defaults={"nom": "ENSISA", "sigle": "ENSISA", "type": "ecole"},
        )
        DomaineMail.objects.get_or_create(
            domaine="uha.fr", defaults={"etablissement": ensisa}
        )

        promos = {}
        for slug, nom in (
            ("ensisa-1a-ir", "ENSISA · 1A IR"),
            ("ensisa-2a-ir", "ENSISA · 2A IR"),
            ("ensisa-3a-ir", "ENSISA · 3A IR"),
        ):
            promos[slug], _ = Espace.objects.get_or_create(
                slug=slug,
                defaults={
                    "nom": nom,
                    "type": Espace.Type.PROMO,
                    "etablissement": ensisa,
                },
            )
        Espace.objects.get_or_create(
            slug="ensisa-tous",
            defaults={
                "nom": "ENSISA · Tous",
                "type": Espace.Type.ETABLISSEMENT,
                "visibilite": Espace.Visibilite.ETABLISSEMENT,
                "etablissement": ensisa,
            },
        )
        promo = promos["ensisa-1a-ir"]
        algo, _ = Cours.objects.get_or_create(
            espace=promo, intitule="Algo & structures", defaults={"couleur": "jaune"}
        )

        lucas = self._utilisateur("lucas.martin@uha.fr", "Lucas", "Martin", promo)
        sarah = self._utilisateur(
            "sarah.bernard@uha.fr",
            "Sarah",
            "Bernard",
            promo,
            role=Adhesion.Role.MODERATEUR,
        )

        sujet, cree = Sujet.objects.get_or_create(
            espace=promo,
            titre="Complexité d'un parcours d'arbre : pourquoi O(n) et pas O(n log n) ?",
            defaults={
                "auteur": lucas,
                "cours": algo,
                "contenu": "Je bloque sur l'exercice 3 du TD…",
            },
        )
        if cree:
            bonne = Reponse.objects.create(
                sujet=sujet, auteur=sarah, contenu="Ton erreur vient du comptage…"
            )
            sujet.valider(bonne)
        self.stdout.write(self.style.SUCCESS("Données de démonstration prêtes."))

    def _utilisateur(self, email, prenom, nom, espace, role=Adhesion.Role.MEMBRE):
        """Retrouve ou crée un compte actif, membre de l'espace."""
        utilisateur, cree = Utilisateur.objects.get_or_create(
            email=email,
            defaults={
                "first_name": prenom,
                "last_name": nom,
                "statut": Utilisateur.Statut.ACTIF,
            },
        )
        if cree:
            utilisateur.set_password(
                "demo-agora-2026"
            )  # mot de passe de démo, à changer
            utilisateur.save()
        Adhesion.objects.get_or_create(
            utilisateur=utilisateur, espace=espace, defaults={"role_espace": role}
        )
        return utilisateur
