from django.http import HttpResponse
from django.urls import path

from apps.accounts.decorators import customer_required, worker_required


@customer_required
def mine(request):
    return HttpResponse("Customer bookings (coming in Stage 2).", content_type="text/plain")


@worker_required
def requests(request):
    return HttpResponse("Provider job requests (coming in Stage 2).", content_type="text/plain")


app_name = "bookings"

urlpatterns = [
    path("", mine, name="mine"),
    path("requests/", requests, name="requests"),
]
