from django.test import TestCase
from django.urls import reverse


class LandingPageTests(TestCase):
    def test_landing_page_renders_sahayvo_branding_stack_and_stats(self):
        response = self.client.get(reverse("dashboard:landing"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")

        self.assertIn("Sahay", html)
        self.assertIn("Greater Noida", html)
        self.assertIn("@tailwindcss/browser@4", html)
        self.assertIn("htmx.org@2", html)
        self.assertIn("text-[var(--sv-on-dark)]", html)
        self.assertIn(">8</strong>", html)
        self.assertIn(">0</strong>", html)
        self.assertNotIn("ServiSure", html)
        self.assertNotIn("servisure", html.lower())

    def test_404_page_renders_custom_template(self):
        response = self.client.get("/this-route-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "We couldn't find that page", status_code=404)
        self.assertContains(response, "Sahay", status_code=404)
