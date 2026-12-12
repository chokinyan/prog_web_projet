from django import template

register = template.Library()


@register.filter
def nom_pour(publication, lecteur):
    return publication.nom_affiche_pour(lecteur)


@register.filter
def initiales_pour(publication, lecteur):
    return publication.initiales_pour(lecteur)
