urlpatterns = []
from django.urls import path

from .views import SignalerView

app_name = 'moderation'

urlpatterns = [
    path('signalements/<int:pk>/', SignalerView.as_view(), name='signaler'),
]
