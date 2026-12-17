from django.core.management.base import BaseCommand
from django.db import transaction

from apps.services.models import City, Locality

GREATER_NOIDA_LOCALITIES = [
    # Central Sectors (each sector strictly separate)
    ("Alpha 1", "alpha-1", "Central Sectors", "201310", 1),
    ("Alpha 2", "alpha-2", "Central Sectors", "201310", 2),
    ("Beta 1", "beta-1", "Central Sectors", "201310", 3),
    ("Beta 2", "beta-2", "Central Sectors", "201310", 4),
    ("Gamma 1", "gamma-1", "Central Sectors", "201310", 5),
    ("Gamma 2", "gamma-2", "Central Sectors", "201310", 6),
    ("Delta 1", "delta-1", "Central Sectors", "201310", 7),
    ("Delta 2", "delta-2", "Central Sectors", "201310", 8),
    ("Delta 3", "delta-3", "Central Sectors", "201310", 9),
    ("Pari Chowk", "pari-chowk", "Central Sectors", "201310", 10),
    # Knowledge & Institutional
    ("Knowledge Park 1", "knowledge-park-1", "Knowledge & Institutional", "201310", 11),
    ("Knowledge Park 2", "knowledge-park-2", "Knowledge & Institutional", "201310", 12),
    ("Knowledge Park 3", "knowledge-park-3", "Knowledge & Institutional", "201310", 13),
    # Residential & Expressway Sectors
    ("Omega 1", "omega-1", "Residential & Expressway Sectors", "201310", 14),
    ("Omicron 1", "omicron-1", "Residential & Expressway Sectors", "201310", 15),
    ("Pi 1", "pi-1", "Residential & Expressway Sectors", "201310", 16),
    ("Phi 1", "phi-1", "Residential & Expressway Sectors", "201310", 17),
    ("Zeta 1", "zeta-1", "Residential & Expressway Sectors", "201310", 18),
    ("Sector 150", "sector-150", "Residential & Expressway Sectors", "201310", 19),
    # Greater Noida West
    ("Techzone 4", "techzone-4", "Greater Noida West", "201306", 20),
    ("Gaur City 1", "gaur-city-1", "Greater Noida West", "201306", 21),
    ("Gaur City 2", "gaur-city-2", "Greater Noida West", "201306", 22),
]


class Command(BaseCommand):
    help = "Idempotently seed Greater Noida and its separate hyperlocal sectors."

    @transaction.atomic
    def handle(self, *args, **options):
        city, _ = City.objects.update_or_create(
            slug="greater-noida",
            defaults={
                "name": "Greater Noida",
                "state": "Uttar Pradesh",
                "is_active": True,
                "display_order": 1,
            },
        )

        created_count = 0
        updated_count = 0
        for name, slug, zone, pincode, order in GREATER_NOIDA_LOCALITIES:
            _, created = Locality.objects.update_or_create(
                city=city,
                slug=slug,
                defaults={
                    "name": name,
                    "zone": zone,
                    "pincode": pincode,
                    "is_active": True,
                    "display_order": order,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {city.name}: {created_count} created, {updated_count} updated "
                f"({len(GREATER_NOIDA_LOCALITIES)} total sectors)."
            )
        )
