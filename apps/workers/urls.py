from django.http import HttpResponse
from django.urls import path

from apps.accounts.decorators import worker_required


def search(request):
    return HttpResponse("Provider search directory (coming in Stage 2).", content_type="text/plain")


@worker_required
def edit_profile(request):
    return HttpResponse("Edit provider profile (coming in Stage 2).", content_type="text/plain")


app_name = "workers"

urlpatterns = [
    path("", search, name="search"),
    path("edit/", edit_profile, name="edit_profile"),
]
