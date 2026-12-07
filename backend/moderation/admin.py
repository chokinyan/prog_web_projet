"""Modèles de modération dans l'admin Django."""
from django.contrib import admin

from .models import EntreeAudit, Signalement


@admin.register(Signalement)
class SignalementAdmin(admin.ModelAdmin):
    """Inspection des signalements."""

    list_display = ['pk', 'motif', 'statut', 'decision', 'emetteur', 'signale_le']
    list_filter = ['statut', 'motif']


@admin.register(EntreeAudit)
class EntreeAuditAdmin(admin.ModelAdmin):
    """Le journal se lit mais ne se modifie pas."""

    list_display = ['date_action', 'acteur', 'action', 'cible_type', 'cible_id']
    list_filter = ['action']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
