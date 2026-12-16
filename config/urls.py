from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Sahayvo Administration"
admin.site.site_title = "Sahayvo Admin"
admin.site.index_title = "Platform management"

urlpatterns = [
    path("", include("apps.dashboard.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("services/", include("apps.services.urls")),
    path("workers/", include("apps.workers.urls")),
    path("bookings/", include("apps.bookings.urls")),
    path("reviews/", include("apps.reviews.urls")),
    path("complaints/", include("apps.complaints.urls")),
    path("admin/", admin.site.urls),
]

# Only public media (profile photos) is ever served at MEDIA_URL in DEBUG;
# PRIVATE_MEDIA_ROOT is intentionally excluded.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
