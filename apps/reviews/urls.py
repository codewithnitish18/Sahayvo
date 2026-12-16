from django.http import HttpResponse
from django.urls import path

from apps.accounts.decorators import worker_required


@worker_required
def received(request):
    return HttpResponse("Provider reviews (coming in Stage 2).", content_type="text/plain")


app_name = "reviews"

urlpatterns = [
    path("received/", received, name="received"),
]
