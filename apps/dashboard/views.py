from django.http import HttpResponse
from django.shortcuts import render

from apps.accounts.decorators import admin_required, customer_required, worker_required
from apps.services.models import ServiceArea, ServiceCategory

DEFAULT_CATEGORIES = [
    {"name": "Plumbing", "slug": "plumbing", "icon": "droplet", "description": "Leaks, taps, pipes, and bathroom fittings"},
    {"name": "Electrical", "slug": "electrical", "icon": "bolt", "description": "Wiring, switches, MCBs, and appliance lines"},
    {"name": "AC & Cooling", "slug": "ac-repair", "icon": "snowflake", "description": "AC servicing, gas refill, and installation"},
    {"name": "Carpentry", "slug": "carpentry", "icon": "hammer", "description": "Doors, hinges, modular repairs, and woodcraft"},
    {"name": "Home Cleaning", "slug": "cleaning", "icon": "sparkles", "description": "Deep kitchen, bathroom, and sofa cleaning"},
    {"name": "Appliance Repair", "slug": "appliances", "icon": "cpu", "description": "Washing machine, fridge, and RO servicing"},
    {"name": "Painting", "slug": "painting", "icon": "paint-brush", "description": "Interior walls, waterproofing, and touch-ups"},
    {"name": "Pest Control", "slug": "pest-control", "icon": "shield", "description": "Safe residential and society treatments"},
]

DEFAULT_AREAS = [
    {"pk": "", "name": "Alpha I & II"},
    {"pk": "", "name": "Beta I & II"},
    {"pk": "", "name": "Gamma I & II"},
    {"pk": "", "name": "Delta I, II & III"},
    {"pk": "", "name": "Omega I & II"},
    {"pk": "", "name": "Pari Chowk"},
    {"pk": "", "name": "Knowledge Park I–III"},
    {"pk": "", "name": "Techzone IV (Greater Noida West)"},
]

TRUST_WEIGHTS = [
    ("Job completion", 25),
    ("Punctuality", 20),
    ("Customer feedback", 20),
    ("Complaint record", 15),
    ("Cancellation record", 10),
    ("Pricing consistency", 10),
]


def landing(request):
    """Render the responsive Sahayvo landing page."""
    db_categories = list(ServiceCategory.objects.filter(is_active=True))
    db_areas = list(ServiceArea.objects.filter(is_active=True))

    categories = db_categories if db_categories else DEFAULT_CATEGORIES
    areas = db_areas if db_areas else DEFAULT_AREAS

    stats = {
        "workers": 0,
        "completed": 0,
        "areas": len(db_areas) if db_areas else len(DEFAULT_AREAS),
        "reviews": 0,
    }
    return render(
        request,
        "landing/index.html",
        {
            "categories": categories,
            "areas": areas,
            "using_default_categories": not bool(db_categories),
            "stats": stats,
            "weights": TRUST_WEIGHTS,
        },
    )


def trust_explained(request):
    """Stage 1 placeholder route for the Trust Score explanation page."""
    return HttpResponse(
        "Sahayvo Trust Score methodology page (coming in Stage 2).",
        content_type="text/plain",
    )


@customer_required
def customer(request):
    return HttpResponse("Customer dashboard (coming in Stage 2).", content_type="text/plain")


@worker_required
def worker(request):
    return HttpResponse("Service provider dashboard (coming in Stage 2).", content_type="text/plain")


@admin_required
def admin(request):
    return HttpResponse("Administrator dashboard (coming in Stage 2).", content_type="text/plain")
