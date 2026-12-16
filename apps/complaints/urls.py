from django.http import HttpResponse
from django.urls import path

from apps.accounts.decorators import customer_required


@customer_required
def mine(request):
    return HttpResponse("Customer complaints (coming in Stage 2).", content_type="text/plain")


app_name = "complaints"

urlpatterns = [
    path("", mine, name="mine"),
]
