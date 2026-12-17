from django.urls import path

from . import views

app_name = "workers"

urlpatterns = [
    path("", views.search, name="search"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/edit/", views.edit_profile, name="edit_profile"),
    path("availability/", views.toggle_availability, name="toggle_availability"),
    path("samples/upload/", views.upload_sample, name="upload_sample"),
    path("samples/<int:sample_id>/delete/", views.delete_sample, name="delete_sample"),
    path("verification/upload/", views.upload_verification, name="upload_verification"),
    path("verification-doc/<int:doc_id>/", views.serve_verification_doc, name="verification_doc"),
    path("admin/verification/", views.admin_verification_queue, name="admin_verification_queue"),
    path(
        "admin/verification/<int:profile_id>/",
        views.admin_verification_decision,
        name="admin_verification_decision",
    ),
    path("<slug:slug>/", views.detail, name="detail"),
]
