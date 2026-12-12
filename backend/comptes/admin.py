from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Campus, DomaineMail, Etablissement, Invitation, Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    """Écran des comptes de /admin/, adapté à la connexion par e-mail."""
    ordering = ('email',)
    list_display = ('email', 'pseudo', 'genre', 'role_global', 'statut', 'is_active')
    list_filter = ('genre', 'role_global', 'statut', 'is_active')
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Informations', {'fields': ('first_name', 'last_name', 'pseudo', 'genre', 'campus')}),
        ('Rôles et statut', {'fields': ('role_global', 'statut', 'suspendu_jusqu_au',
                                        'is_active', 'is_staff', 'is_superuser',
                                        'groups', 'user_permissions')}),
        ('Dates importantes', {'fields': ('last_login', 'date_joined',
                                          'email_verifie_le', 'derniere_activite')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'statut',
                       'password1', 'password2'),
        }),
    )
    search_fields = ('email', 'pseudo', 'first_name', 'last_name')

    def get_changeform_initial_data(self, request):
        """Un compte créé par un admin est « actif » : il peut se connecter."""
        return {'statut': Utilisateur.Statut.ACTIF,
                **super().get_changeform_initial_data(request)}


admin.site.register([Etablissement, DomaineMail, Campus, Invitation])
