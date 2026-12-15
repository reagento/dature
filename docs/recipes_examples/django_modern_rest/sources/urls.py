from django.urls import path

from .views import HealthController

urlpatterns = [path("health/", HealthController.as_view())]
