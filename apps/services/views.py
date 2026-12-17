from django.shortcuts import render

from apps.dashboard.views import build_landing_context


def categories(request):
    """Public directory of active service categories and Greater Noida localities."""
    return render(request, "landing/index.html", build_landing_context())
