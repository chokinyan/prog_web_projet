<<<<<<< HEAD
from django import forms

from .models import Cours, Reponse, Sujet


class SujetForm(forms.ModelForm):
    class Meta:
        model = Sujet
        fields = ["titre", "cours", "contenu", "anonyme"]

    def __init__(self, *args, espace, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cours"].queryset = Cours.objects.filter(espace=espace)
        if not espace.anonymat_autorise:
            del self.fields["anonyme"]


class ReponseForm(forms.ModelForm):
    class Meta:
        model = Reponse
        fields = ["contenu", "anonyme"]
=======
"""Formulaires du forum."""

from django import forms

from .models import Cours, Espace, Reponse, Sujet


class SujetForm(forms.ModelForm):
    """« Écrire un sujet » : école et formation, cours, titre, texte, anonymat."""

    class Meta:
        model = Sujet
        fields = ("espace", "cours", "titre", "contenu", "anonyme")
        labels = {
            "espace": "École et formation",
            "cours": "Cours (facultatif)",
            "titre": "Titre",
            "contenu": "Détails",
            "anonyme": "publier anonymement",
        }
        widgets = {
            "espace": forms.Select(attrs={"class": "champ__saisie"}),
            "cours": forms.Select(attrs={"class": "champ__saisie"}),
            "titre": forms.TextInput(
                attrs={"class": "champ__saisie", "placeholder": "Ta question en une phrase"}
            ),
            "contenu": forms.Textarea(
                attrs={
                    "class": "champ__saisie champ__saisie--zone",
                    "rows": 5,
                    "placeholder": "Explique ce que tu as essayé…",
                }
            ),
            "anonyme": forms.CheckboxInput(attrs={"role": "switch"}),
        }

    def __init__(self, *args, utilisateur, **kwargs):
        """``utilisateur`` : l'auteur, qui limite les formations proposées."""
        super().__init__(*args, **kwargs)
        self.instance.auteur = utilisateur

        espaces = (
            Espace.objects.accessibles_a(utilisateur)
            .select_related("etablissement")
            .order_by("etablissement__sigle", "nom")
        )
        cours = (
            Cours.objects.filter(espace__in=espaces)
            .select_related("espace")
            .order_by("espace__nom", "intitule")
        )
        # queryset : ce que le serveur accepte. choices : ce que la liste affiche.
        self.fields["espace"].queryset = espaces
        self.fields["espace"].choices = self._choix_groupes(
            "Choisis une formation",
            espaces,
            lambda e: e.etablissement.sigle if e.etablissement else "Sans école",
        )
        self.fields["cours"].queryset = cours
        self.fields["cours"].choices = self._choix_groupes(
            "Aucun cours", cours, lambda c: c.espace.nom
        )

    @staticmethod
    def _choix_groupes(choix_vide, objets, nom_du_groupe):
        """Choix d'une liste déroulante, rangés par groupe (<optgroup>)."""
        groupes = {}
        for objet in objets:
            groupes.setdefault(nom_du_groupe(objet), []).append((objet.pk, str(objet)))
        return [("", choix_vide), *groupes.items()]

    def clean(self):
        """Vérifie que le cours et l'anonymat vont avec la formation choisie."""
        donnees = super().clean()
        espace, cours = donnees.get("espace"), donnees.get("cours")
        if espace and cours and cours.espace != espace:
            self.add_error("cours", "Ce cours n'appartient pas à la formation choisie.")
        if espace and donnees.get("anonyme") and not espace.anonymat_autorise:
            self.add_error("anonyme", "L'anonymat n'est pas autorisé dans cet espace.")
        return donnees


class SujetModificationForm(forms.ModelForm):
    """Modifier son sujet : cours, titre et texte (ni la formation ni l'anonymat)."""

    class Meta:
        model = Sujet
        fields = ("cours", "titre", "contenu")
        labels = SujetForm.Meta.labels
        widgets = SujetForm.Meta.widgets

    def __init__(self, *args, **kwargs):
        """Seuls les cours de la formation du sujet sont proposés."""
        super().__init__(*args, **kwargs)
        self.fields["cours"].queryset = Cours.objects.filter(
            espace=self.instance.espace
        ).order_by("intitule")
        self.fields["cours"].empty_label = "Aucun cours"


class ReponseModificationForm(forms.ModelForm):
    """Modifier sa réponse : le texte seulement."""

    class Meta:
        model = Reponse
        fields = ("contenu",)
        labels = {"contenu": "Ta réponse"}
        widgets = {
            "contenu": forms.Textarea(
                attrs={"class": "champ__saisie champ__saisie--zone", "rows": 8}
            ),
        }


class ReponseForm(forms.ModelForm):
    """« Ta réponse », sous un sujet : le texte et l'anonymat."""

    class Meta:
        model = Reponse
        fields = ("contenu", "anonyme")
        labels = {"contenu": "Ta réponse", "anonyme": "publier anonymement"}
        widgets = {
            "contenu": forms.Textarea(
                attrs={
                    "class": "champ__saisie champ__saisie--zone",
                    "rows": 4,
                    "placeholder": "Écris ta réponse…",
                }
            ),
            "anonyme": forms.CheckboxInput(attrs={"role": "switch"}),
        }

    def __init__(self, *args, utilisateur, sujet, **kwargs):
        """L'auteur et le sujet viennent du serveur, jamais du formulaire."""
        super().__init__(*args, **kwargs)
        self.instance.auteur = utilisateur
        self.sujet = sujet
        if sujet:
            self.instance.sujet = sujet

    def clean_anonyme(self):
        """Refuse l'anonymat si l'espace du sujet ne l'autorise pas."""
        anonyme = self.cleaned_data["anonyme"]
        if anonyme and self.sujet and not self.sujet.espace.anonymat_autorise:
            raise forms.ValidationError("L'anonymat n'est pas autorisé dans cet espace.")
        return anonyme
>>>>>>> a41fd9f356db7f19a3f8f597dcb24a03ef18e906
