from io import StringIO

from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase

from apps.services.models import City, Locality


class CityLocalityTests(TestCase):
    def test_seed_locations_is_idempotent_and_keeps_sectors_separate(self):
        out = StringIO()
        call_command("seed_locations", stdout=out)
        call_command("seed_locations", stdout=out)

        self.assertEqual(City.objects.filter(slug="greater-noida").count(), 1)
        city = City.objects.get(slug="greater-noida")
        self.assertEqual(city.state, "Uttar Pradesh")

        expected_slugs = {
            "alpha-1",
            "alpha-2",
            "beta-1",
            "beta-2",
            "gamma-1",
            "gamma-2",
            "delta-1",
            "delta-2",
            "delta-3",
            "pari-chowk",
            "knowledge-park-1",
            "knowledge-park-2",
            "knowledge-park-3",
            "omega-1",
            "omicron-1",
            "pi-1",
            "phi-1",
            "zeta-1",
            "techzone-4",
            "gaur-city-1",
            "gaur-city-2",
            "sector-150",
        }
        actual_slugs = set(Locality.objects.filter(city=city).values_list("slug", flat=True))
        self.assertEqual(actual_slugs, expected_slugs)
        self.assertEqual(Locality.objects.filter(city=city).count(), 22)

    def test_locality_slug_unique_per_city_but_allowed_across_cities(self):
        c1 = City.objects.create(name="Greater Noida", slug="greater-noida")
        c2 = City.objects.create(name="Noida", slug="noida")

        Locality.objects.create(city=c1, name="Sector 150", slug="sector-150", zone="Expressway")
        Locality.objects.create(city=c2, name="Sector 150", slug="sector-150", zone="Expressway")

        with self.assertRaises(IntegrityError):
            Locality.objects.create(city=c1, name="Duplicate", slug="sector-150", zone="Expressway")
