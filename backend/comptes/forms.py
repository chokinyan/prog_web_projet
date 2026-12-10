# comptes/forms.py
"""Formulaires d'inscription et de connexion."""
from django import forms
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm

from forum.models import Adhesion, Espace
from .models import DomaineMail, Utilisateur


class ConnexionForm(AuthenticationForm):
    """Connexion par e-mail + mot de passe, avec un message pour les comptes en attente."""

    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'Adresse e-mail ou mot de passe incorrect.',
    }

    def clean(self):
        email = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')
        if email and password:
            email = email.strip().lower()
            self.cleaned_data['username'] = email
            self.user_cache = authenticate(
                self.request, username=email, password=password
            )
            if self.user_cache is None:
                utilisateur = Utilisateur.objects.filter(email=email).first()
                if (
                    utilisateur
                    and utilisateur.statut == Utilisateur.Statut.EN_ATTENTE
                    and utilisateur.check_password(password)
                ):
                    raise forms.ValidationError(
                        'Validation du compte en attente',
                        code='compte_en_attente',
                    )
                raise self.get_invalid_login_error()

            self.confirm_login_allowed(self.user_cache)
        return self.cleaned_data

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.est_suspendu:
            if user.suspendu_jusqu_au is None:
                raise forms.ValidationError(
                    'Ton compte est suspendu.',
                    code='suspendu',
                )
            raise forms.ValidationError(
                'Ton compte est suspendu jusqu\'au %(date)s.',
                params={'date': user.suspendu_jusqu_au.strftime('%d/%m/%Y')},
                code='suspendu',
            )


class InscriptionForm(forms.ModelForm):
    """Demande d'accès : crée un compte en attente de validation."""

    espace = forms.ModelChoiceField(
        queryset=Espace.objects.filter(type=Espace.Type.PROMO).order_by('nom'),
        label='Espace demandé', empty_label=None)
    password1 = forms.CharField(label='Mot de passe', widget=forms.PasswordInput,
                                help_text='8 caractères minimum')
    password2 = forms.CharField(label='Confirme le mot de passe', widget=forms.PasswordInput)
    charte = forms.BooleanField(label="J'accepte les règles de la classe")

    class Meta:
        model = Utilisateur
        fields = ['first_name', 'last_name', 'email', 'genre']

    def clean_email(self):
        """Refuse les adresses hors des domaines universitaires autorisés."""
        email = self.cleaned_data['email'].lower()
        domaine = email.rsplit('@', 1)[-1]
        autorises = set(DomaineMail.objects.filter(actif=True).values_list('domaine', flat=True))
        if not autorises:
            autorises = set(settings.AGORA_DOMAINES_PAR_DEFAUT)
        if domaine not in autorises:
            raise forms.ValidationError(
                'Utilise ton adresse universitaire (%(domaines)s).',
                params={'domaines': ', '.join('@' + d for d in sorted(autorises))})
        return email

    def clean(self):
        donnees = super().clean()
        mdp1, mdp2 = donnees.get('password1'), donnees.get('password2')
        if mdp1 and mdp2 and mdp1 != mdp2:
            self.add_error('password2', 'Les deux mots de passe ne sont pas identiques.')
        if mdp1:
            # Les validateurs de AUTH_PASSWORD_VALIDATORS (longueur, mot trop courant…)
            try:
                password_validation.validate_password(mdp1, self.instance)
            except forms.ValidationError as erreur:
                self.add_error('password1', erreur)
        return donnees

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.set_password(self.cleaned_data['password1'])
        utilisateur.statut = Utilisateur.Statut.EN_ATTENTE
        if commit:
            utilisateur.save()
            Adhesion.objects.create(utilisateur=utilisateur, espace=self.cleaned_data['espace'])
        return utilisateur
