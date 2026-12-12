from django.contrib import admin
from .models import EntreeAudit, Signalement


@admin.register(Signalement)
class SignalementAdmin(admin.ModelAdmin):
    """Écran des signalements."""
    list_display = ('publication', 'emetteur', 'motif', 'statut', 'signale_le', 'traite_par')
    list_filter = ('motif', 'statut')
    search_fields = ('commentaire',)


@admin.register(EntreeAudit)
class EntreeAuditAdmin(admin.ModelAdmin):
    """Journal d'audit."""
    list_display = ('acteur', 'action', 'cible_type', 'cible_id', 'date_action', 'adresse_ip')
    list_filter = ('action',)
