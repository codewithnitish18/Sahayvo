from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("trust-score/", views.trust_explained, name="trust_explained"),
    path("dashboard/", views.customer, name="customer"),
    path("worker/", views.worker, name="worker"),
    path("admin-dashboard/", views.admin, name="admin"),
]
