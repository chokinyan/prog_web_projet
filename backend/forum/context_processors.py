"""Variables ajoutées à tous les gabarits (voir TEMPLATES dans settings.py)."""

from .models import Notification


def notifications(request):
    """``nb_notifications`` : nombre de notifications non lues du compte connecté."""
    utilisateur = getattr(request, "user", None)
    if not (utilisateur and utilisateur.is_authenticated):
        return {}
    # On passe la méthode, sans l'appeler : la base n'est interrogée que si le
    # gabarit affiche le compteur.
    return {"nb_notifications": Notification.objects.visibles_par(utilisateur).non_lues().count}
