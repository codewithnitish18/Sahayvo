from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.dashboard.views import build_landing_context, build_trust_strip


class LandingPageTests(TestCase):
    def test_landing_page_renders_service_picker_collage_and_sections(self):
        call_command("seed_locations")
        response = self.client.get(reverse("dashboard:landing"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")

        # Navbar labels & CTAs
        self.assertIn("Find Workers", html)
        self.assertIn("Join as a Worker", html)
        self.assertIn("Sign up", html)
        self.assertNotIn("Join Free", html)
        self.assertNotIn("Find Specialists", html)

        # Service picker hero & 3x2 service tiles
        self.assertIn("Trusted local workers for your home.", html)
        self.assertIn("What are you looking for?", html)
        for label in ("Electrician", "Plumber", "AC Repair", "Carpenter", "Painter", "Cleaning"):
            self.assertIn(label, html)
        self.assertIn("From ₹199", html)
        self.assertNotIn("From ₹199+", html)

        # 2x2 animated photorealistic collage images
        for img in (
            "collage-electrical.jpg",
            "collage-plumbing.jpg",
            "collage-ac.jpg",
            "collage-carpentry.jpg",
        ):
            self.assertIn(img, html)
        self.assertIn("sv-kb-a", html)
        self.assertNotIn("sv-hero-motion-toggle", html)

        # Plain trust bar (no awkward zeros)
        self.assertIn("ID-Verified Workers", html)
        self.assertIn("Real Booking Reviews", html)
        self.assertIn("Direct Cash &amp; UPI", html)
        self.assertIn("22 Greater Noida Sectors", html)

        # Lower sections & pickup line
        self.assertIn("Simple, honest ratings you can trust.", html)
        self.assertIn("See how the 100-point score works", html)
        self.assertIn("Good work should build your name.", html)
        self.assertIn("Looking for regular work in your area? Join Sahayvo for free.", html)
        self.assertIn("Available across Greater Noida", html)
        self.assertIn("How do I pay the worker?", html)
        self.assertIn("How are workers verified?", html)
        self.assertIn('value="alpha-1"', html)
        self.assertIn('value="alpha-2"', html)
        self.assertIn("?locality=pari-chowk", html)
        self.assertIn("?locality=gaur-city-1", html)

        # Video tag omitted when hero-loop.mp4 is absent (zero 404s)
        self.assertNotIn("hero-loop.mp4", html)

        # No legacy ServiSure or academic wording
        self.assertNotIn("ServiSure", html)
        self.assertNotIn("servisure", html.lower())
        self.assertNotIn("academic", html.lower())

    def test_conditional_video_and_pause_button_render_when_video_exists(self):
        call_command("seed_locations")
        ctx = build_landing_context()
        ctx["has_hero_video"] = True
        req = RequestFactory().get("/")
        html = render_to_string("landing/index.html", ctx, request=req)
        self.assertIn("hero-loop.mp4", html)
        self.assertIn("sv-hero-motion-toggle", html)

    def test_threshold_aware_trust_strip_switches_at_five(self):
        launch = build_trust_strip(sectors_count=22, workers=4, completed=2, reviews=1)
        self.assertEqual(launch[0]["title"], "ID-Verified Workers")
        self.assertEqual(launch[3]["title"], "22 Greater Noida Sectors")

        live = build_trust_strip(sectors_count=22, workers=7, completed=12, reviews=5)
        self.assertEqual(live[0]["title"], "7 ID-Verified Workers")
        self.assertEqual(live[1]["title"], "5 Real Booking Reviews")
        self.assertEqual(live[1]["subtitle"], "Across 12 completed jobs")

    def test_404_page_renders_custom_template(self):
        response = self.client.get("/this-route-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "We couldn't find that page", status_code=404)
        self.assertContains(response, "Find Workers", status_code=404)
