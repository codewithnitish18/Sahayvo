from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render

from apps.accounts.decorators import admin_required, customer_required, worker_required
from apps.services.models import Locality, ServiceCategory

LAUNCH_STAT_THRESHOLD = 5

DEFAULT_CATEGORIES = [
    {
        "name": "Electrician",
        "slug": "electrical",
        "icon": "bolt",
        "price_hint": "₹199",
        "description": "Switches, wiring, fans & MCBs",
    },
    {
        "name": "Plumber",
        "slug": "plumbing",
        "icon": "droplet",
        "price_hint": "₹199",
        "description": "Taps, leaks, pipes & tanks",
    },
    {
        "name": "AC Repair",
        "slug": "ac-repair",
        "icon": "snowflake",
        "price_hint": "₹399",
        "description": "Service, gas refill & install",
    },
    {
        "name": "Carpenter",
        "slug": "carpentry",
        "icon": "hammer",
        "price_hint": "₹249",
        "description": "Doors, locks, hinges & wood",
    },
    {
        "name": "Painter",
        "slug": "painting",
        "icon": "paint-brush",
        "price_hint": "₹499",
        "description": "Rooms, putty & damp-proofing",
    },
    {
        "name": "Cleaning",
        "slug": "cleaning",
        "icon": "sparkles",
        "price_hint": "₹349",
        "description": "Kitchen, bathroom & sofa",
    },
]

DEFAULT_LOCALITIES = [
    {"name": "Alpha 1", "slug": "alpha-1", "zone": "Central Sectors"},
    {"name": "Alpha 2", "slug": "alpha-2", "zone": "Central Sectors"},
    {"name": "Beta 1", "slug": "beta-1", "zone": "Central Sectors"},
    {"name": "Beta 2", "slug": "beta-2", "zone": "Central Sectors"},
    {"name": "Gamma 1", "slug": "gamma-1", "zone": "Central Sectors"},
    {"name": "Gamma 2", "slug": "gamma-2", "zone": "Central Sectors"},
    {"name": "Delta 1", "slug": "delta-1", "zone": "Central Sectors"},
    {"name": "Delta 2", "slug": "delta-2", "zone": "Central Sectors"},
    {"name": "Delta 3", "slug": "delta-3", "zone": "Central Sectors"},
    {"name": "Pari Chowk", "slug": "pari-chowk", "zone": "Central Sectors"},
    {"name": "Knowledge Park 1", "slug": "knowledge-park-1", "zone": "Knowledge & Institutional"},
    {"name": "Knowledge Park 2", "slug": "knowledge-park-2", "zone": "Knowledge & Institutional"},
    {"name": "Knowledge Park 3", "slug": "knowledge-park-3", "zone": "Knowledge & Institutional"},
    {"name": "Techzone 4", "slug": "techzone-4", "zone": "Greater Noida West"},
    {"name": "Gaur City 1", "slug": "gaur-city-1", "zone": "Greater Noida West"},
    {"name": "Gaur City 2", "slug": "gaur-city-2", "zone": "Greater Noida West"},
]

TRUST_SIGNALS = [
    {
        "key": "completion",
        "label": "Job completion",
        "weight": 25,
        "detail": "Share of accepted bookings finished cleanly without dropping mid-job.",
    },
    {
        "key": "punctuality",
        "label": "Punctuality",
        "weight": 20,
        "detail": "On-time arrival confirmed by customers after the visit.",
    },
    {
        "key": "feedback",
        "label": "Customer feedback",
        "weight": 20,
        "detail": "Booking-verified 1–5 star ratings smoothed so one outlier never skews the score.",
    },
    {
        "key": "complaint",
        "label": "Complaint record",
        "weight": 15,
        "detail": "Only administrator-upheld complaints on real bookings lower this score.",
    },
    {
        "key": "cancellation",
        "label": "Cancellation record",
        "weight": 10,
        "detail": "Tracks last-minute worker cancellations after accepting a booking.",
    },
    {
        "key": "pricing",
        "label": "Pricing consistency",
        "weight": 10,
        "detail": "Checks that the final Cash or UPI bill matches the agreed quote.",
    },
]


def _live_platform_counts() -> tuple[int, int, int]:
    """Return live counts for (listed_workers, completed_bookings, visible_reviews)."""
    workers = 0
    completed = 0
    reviews = 0
    try:
        from apps.workers.models import WorkerProfile

        workers = WorkerProfile.objects.listed().count()
    except (ImportError, AttributeError):
        pass
    try:
        from apps.bookings.models import Booking, BookingStatus

        completed = Booking.objects.filter(status=BookingStatus.COMPLETED).count()
    except (ImportError, AttributeError):
        pass
    try:
        from apps.reviews.models import Review

        reviews = Review.objects.filter(is_visible=True).count()
    except (ImportError, AttributeError):
        pass
    return workers, completed, reviews


def build_trust_strip(
    sectors_count: int,
    workers: int = 0,
    completed: int = 0,
    reviews: int = 0,
) -> list[dict]:
    """
    Return plain-English trust commitments while live counts are below 5;
    automatically surface real PostgreSQL totals once 5+ workers/bookings/reviews exist.
    """
    if (
        workers >= LAUNCH_STAT_THRESHOLD
        and completed >= LAUNCH_STAT_THRESHOLD
        and reviews >= LAUNCH_STAT_THRESHOLD
    ):
        return [
            {
                "icon": "shield",
                "title": f"{workers} ID-Verified Workers",
                "subtitle": "Active across Greater Noida",
            },
            {
                "icon": "star",
                "title": f"{reviews} Real Booking Reviews",
                "subtitle": f"Across {completed} completed jobs",
            },
            {
                "icon": "wallet",
                "title": "Direct Cash & UPI",
                "subtitle": "0% commission for workers",
            },
            {
                "icon": "pin",
                "title": f"{sectors_count} Greater Noida Sectors",
                "subtitle": "Alpha 1, Alpha 2 & more",
            },
        ]
    return [
        {
            "icon": "shield",
            "title": "ID-Verified Workers",
            "subtitle": "Checked before going live",
        },
        {
            "icon": "star",
            "title": "Real Booking Reviews",
            "subtitle": "Only real customers can rate",
        },
        {
            "icon": "wallet",
            "title": "Direct Cash & UPI",
            "subtitle": "0% commission for workers",
        },
        {
            "icon": "pin",
            "title": f"{sectors_count} Greater Noida Sectors",
            "subtitle": "Alpha 1, Alpha 2 & more",
        },
    ]


PRICE_HINTS = {
    "electrical": "₹199",
    "plumbing": "₹199",
    "ac-repair": "₹399",
    "carpentry": "₹249",
    "painting": "₹499",
    "cleaning": "₹349",
}


def build_landing_context() -> dict:
    """Build shared context for the landing page and services directory."""
    db_categories = list(ServiceCategory.objects.filter(is_active=True))
    for cat in db_categories:
        cat.price_hint = PRICE_HINTS.get(cat.slug, "")
    db_localities = list(
        Locality.objects.filter(is_active=True, city__is_active=True).select_related("city")
    )

    categories = db_categories if db_categories else DEFAULT_CATEGORIES
    localities = db_localities if db_localities else DEFAULT_LOCALITIES
    sectors_count = len(localities)

    workers, completed, reviews = _live_platform_counts()
    has_hero_video = (Path(settings.BASE_DIR) / "static" / "videos" / "hero-loop.mp4").exists()

    return {
        "categories": categories,
        "localities": localities,
        "sectors_count": sectors_count,
        "has_hero_video": has_hero_video,
        "trust_signals": TRUST_SIGNALS,
        "trust_strip": build_trust_strip(
            sectors_count=sectors_count,
            workers=workers,
            completed=completed,
            reviews=reviews,
        ),
    }


def landing(request):
    """Render the responsive Sahayvo landing page."""
    return render(request, "landing/index.html", build_landing_context())


def trust_explained(request):
    """Placeholder route for the dedicated Trust Score methodology page."""
    return HttpResponse(
        "Sahayvo Trust Score methodology page (coming in Stage 3).",
        content_type="text/plain",
    )


@customer_required
def customer(request):
    return HttpResponse("Customer dashboard (coming in Stage 3).", content_type="text/plain")


@worker_required
def worker(request):
    from apps.workers.views import dashboard as worker_dashboard

    return worker_dashboard(request)


@admin_required
def admin(request):
    from apps.workers.views import admin_verification_queue

    return admin_verification_queue(request)
