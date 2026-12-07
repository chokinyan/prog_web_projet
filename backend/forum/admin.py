from django.contrib import admin
from .models import Adhesion, Cours, Espace, PieceJointe, Reponse, Sujet, Vote


class AdhesionInline(admin.TabularInline):
    model = Adhesion
    extra = 0


@admin.register(Espace)
class EspaceAdmin(admin.ModelAdmin):
    list_display = ('nom', 'type', 'visibilite', 'etablissement')
    list_filter = ('type', 'visibilite')
    search_fields = ('nom', 'slug')
    prepopulated_fields = {'slug': ('nom',)}
    inlines = (AdhesionInline,)


@admin.register(Sujet)
class SujetAdmin(admin.ModelAdmin):
    list_display = ('titre', 'espace', 'auteur', 'anonyme', 'statut', 'epingle', 'cree_le')
    list_filter = ('espace', 'statut', 'epingle')
    search_fields = ('titre', 'contenu')


@admin.register(Reponse)
class ReponseAdmin(admin.ModelAdmin):
    list_display = ('sujet', 'auteur', 'anonyme', 'cree_le')
    list_filter = ('anonyme',)
    search_fields = ('contenu',)


admin.site.register([Cours, PieceJointe, Vote, Adhesion])
