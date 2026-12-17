from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Role
from apps.services.models import Locality, ServiceCategory
from apps.workers.models import VerificationStatus, WorkerProfile

User = get_user_model()

SAMPLE_WORKERS = [
    {
        "email": "rajesh.sample@sahayvo.local",
        "first_name": "Rajesh",
        "last_name": "Kumar",
        "phone": "9811001101",
        "display_name": "Rajesh Kumar",
        "bio": "10+ years handling apartment wiring, MCB tripping, inverter backup, and ceiling fan installation.",
        "years_experience": 10,
        "starting_visit_charge": 199,
        "certification_title": "ITI Electrician",
        "verification_status": VerificationStatus.VERIFIED,
        "is_available_today": True,
        "services": ["electrical"],
        "localities": ["alpha-1", "beta-1", "pari-chowk"],
    },
    {
        "email": "suresh.sample@sahayvo.local",
        "first_name": "Suresh",
        "last_name": "Verma",
        "phone": "9811001102",
        "display_name": "Suresh Verma",
        "bio": "Quick leak fixes, mixer tap replacement, bathroom fittings, and motor line checks.",
        "years_experience": 7,
        "starting_visit_charge": 199,
        "certification_title": "",
        "verification_status": VerificationStatus.VERIFIED,
        "is_available_today": True,
        "services": ["plumbing"],
        "localities": ["alpha-2", "gamma-1", "gamma-2"],
    },
    {
        "email": "imran.sample@sahayvo.local",
        "first_name": "Imran",
        "last_name": "Khan",
        "phone": "9811001103",
        "display_name": "Imran Khan",
        "bio": "Split & window AC deep cleaning, gas top-up, and seasonal maintenance across Greater Noida West.",
        "years_experience": 6,
        "starting_visit_charge": 399,
        "certification_title": "",
        "verification_status": VerificationStatus.UNSUBMITTED,
        "is_available_today": True,
        "services": ["ac-repair"],
        "localities": ["gaur-city-1", "gaur-city-2", "techzone-4"],
    },
]


class Command(BaseCommand):
    help = "Local dev helper ONLY: seed sample workers to test hyperlocal search across Alpha 1/Alpha 2."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_locations")
        call_command("seed_services")

        for item in SAMPLE_WORKERS:
            user, created = User.objects.get_or_create(
                email=item["email"],
                defaults={
                    "first_name": item["first_name"],
                    "last_name": item["last_name"],
                    "phone": item["phone"],
                },
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
            user.add_role(Role.WORKER)

            profile, _ = WorkerProfile.objects.update_or_create(
                user=user,
                defaults={
                    "display_name": item["display_name"],
                    "bio": item["bio"],
                    "phone_number": item["phone"],
                    "years_experience": item["years_experience"],
                    "starting_visit_charge": item["starting_visit_charge"],
                    "certification_title": item["certification_title"],
                    "verification_status": item["verification_status"],
                    "is_available_today": item["is_available_today"],
                    "is_active": True,
                },
            )
            profile.services.set(ServiceCategory.objects.filter(slug__in=item["services"]))
            profile.localities.set(Locality.objects.filter(slug__in=item["localities"]))

        self.stdout.write(self.style.SUCCESS(f"Seeded {len(SAMPLE_WORKERS)} local dev sample workers."))
