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
