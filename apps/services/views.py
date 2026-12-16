from django.shortcuts import render

from apps.dashboard.views import DEFAULT_AREAS, DEFAULT_CATEGORIES, TRUST_WEIGHTS

from .models import ServiceArea, ServiceCategory


def categories(request):
    """Public directory of active service categories and Greater Noida localities."""
    db_categories = list(ServiceCategory.objects.filter(is_active=True))
    db_areas = list(ServiceArea.objects.filter(is_active=True))
    return render(
        request,
        "landing/index.html",
        {
            "categories": db_categories if db_categories else DEFAULT_CATEGORIES,
            "areas": db_areas if db_areas else DEFAULT_AREAS,
            "stats": {
                "workers": 0,
                "completed": 0,
                "areas": len(db_areas) if db_areas else len(DEFAULT_AREAS),
                "reviews": 0,
            },
            "weights": TRUST_WEIGHTS,
        },
    )
