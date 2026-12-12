from django.contrib import admin
from .models import Adhesion, Cours, Espace, Notification, PieceJointe, Reponse, Sujet, Vote


class AdhesionInline(admin.TabularInline):
    """Les membres, modifiables depuis la fiche d'un espace."""
    model = Adhesion
    extra = 0


@admin.register(Espace)
class EspaceAdmin(admin.ModelAdmin):
    """Écran des espaces."""
    list_display = ('nom', 'type', 'visibilite', 'etablissement')
    list_filter = ('type', 'visibilite')
    search_fields = ('nom', 'slug')
    prepopulated_fields = {'slug': ('nom',)}
    inlines = (AdhesionInline,)


@admin.register(Sujet)
class SujetAdmin(admin.ModelAdmin):
    """Écran des sujets."""
    list_display = ('titre', 'espace', 'auteur', 'anonyme', 'statut', 'epingle', 'cree_le')
    list_filter = ('espace', 'statut', 'epingle')
    search_fields = ('titre', 'contenu')


@admin.register(Reponse)
class ReponseAdmin(admin.ModelAdmin):
    """Écran des réponses."""
    list_display = ('sujet', 'auteur', 'anonyme', 'cree_le')
    list_filter = ('anonyme',)
    search_fields = ('contenu',)


admin.site.register([Cours, PieceJointe, Vote, Adhesion, Notification])
