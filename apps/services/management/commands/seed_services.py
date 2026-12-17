from django.core.management.base import BaseCommand
from django.db import transaction

from apps.services.models import ServiceCategory

CORE_CATEGORIES = [
    ("Electrician", "electrical", "bolt", "Switches, wiring, fans, and MCB repairs", 1),
    ("Plumber", "plumbing", "droplet", "Taps, leaks, pipes, and tank fittings", 2),
    ("AC Repair", "ac-repair", "snowflake", "AC servicing, gas refill, and installation", 3),
    ("Carpenter", "carpentry", "hammer", "Doors, locks, hinges, and modular woodwork", 4),
    ("Painter", "painting", "paint-brush", "Rooms, putty, and damp-proofing", 5),
    ("Cleaning", "cleaning", "sparkles", "Kitchen, bathroom, and sofa cleaning", 6),
]


class Command(BaseCommand):
    help = "Idempotently seed the 6 core Sahayvo service categories."

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        for name, slug, icon, desc, order in CORE_CATEGORIES:
            _, was_created = ServiceCategory.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "icon": icon,
                    "description": desc,
                    "display_order": order,
                    "is_active": True,
                },
            )
            if was_created:
                created += 1
        self.stdout.write(
            self.style.SUCCESS(f"Seeded {len(CORE_CATEGORIES)} service categories ({created} new).")
        )
