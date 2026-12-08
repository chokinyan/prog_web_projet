from django.contrib import admin
from django.urls import include, path

# Custom 404 error view
handler404 = "forum.views.err404"
# Custom 500 error view
handler500 = "forum.views.err500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("comptes.urls")),
    path("", include("forum.urls")),
    path("api/", include("moderation.urls", namespace="api")),
    path("moderation/", include("moderation.urls")),
]
