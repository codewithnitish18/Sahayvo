from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views import View

from apps.accounts.decorators import (
    AdminRequiredMixin,
    CustomerRequiredMixin,
    WorkerRequiredMixin,
)
from apps.accounts.models import Role

User = get_user_model()


class _CustomerCBV(CustomerRequiredMixin, View):
    def get(self, request):
        return HttpResponse("ok")


class _WorkerCBV(WorkerRequiredMixin, View):
    def get(self, request):
        return HttpResponse("ok")


class _AdminCBV(AdminRequiredMixin, View):
    def get(self, request):
        return HttpResponse("ok")


class AccessControlTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="cust@sahayvo.test", password="Password!123", first_name="Cust"
        )
        self.customer.add_role(Role.CUSTOMER)

        self.worker = User.objects.create_user(
            email="work@sahayvo.test", password="Password!123", first_name="Work"
        )
        self.worker.add_role(Role.WORKER)

        self.admin = User.objects.create_superuser(
            email="admin@sahayvo.test", password="Password!123", first_name="Admin"
        )

    def test_anonymous_user_redirected_to_login_with_next(self):
        for name in ("dashboard:customer", "dashboard:worker", "dashboard:admin", "accounts:profile"):
            target = reverse(name)
            resp = self.client.get(target)
            self.assertEqual(resp.status_code, 302)
            self.assertTrue(resp.headers["Location"].startswith(reverse("accounts:login")))
            self.assertIn(f"next={target}", resp.headers["Location"])

    def test_role_isolation_enforced(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("dashboard:customer")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard:worker")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard:admin")).status_code, 403)

        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(reverse("dashboard:worker")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard:customer")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard:admin")).status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("dashboard:admin")).status_code, 200)

    def test_customer_adds_worker_role_on_same_account_and_switches_views(self):
        original_id = self.customer.pk
        self.client.force_login(self.customer)

        resp = self.client.post(reverse("accounts:add_role", args=[Role.WORKER]))
        self.assertRedirects(resp, reverse("workers:edit_profile"), fetch_redirect_response=False)

        self.customer.refresh_from_db()
        self.assertEqual(self.customer.pk, original_id)
        self.assertEqual(User.objects.filter(email="cust@sahayvo.test").count(), 1)
        self.assertTrue(self.customer.is_customer)
        self.assertTrue(self.customer.is_worker)
        self.assertEqual(self.client.session.get("active_view"), Role.WORKER)

        resp = self.client.post(reverse("accounts:switch_view", args=[Role.CUSTOMER]), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.redirect_chain[-1][0], reverse("dashboard:customer"))
        self.assertEqual(self.client.session.get("active_view"), Role.CUSTOMER)

        resp = self.client.post(reverse("accounts:switch_view", args=[Role.WORKER]), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.redirect_chain[-1][0], reverse("dashboard:worker"))
        self.assertEqual(self.client.session.get("active_view"), Role.WORKER)

    def test_switching_to_unheld_role_returns_404(self):
        self.client.force_login(self.customer)
        resp = self.client.post(reverse("accounts:switch_view", args=[Role.WORKER]))
        self.assertEqual(resp.status_code, 404)

    def test_cbv_role_mixins_enforce_access(self):
        factory = RequestFactory()
        req = factory.get("/test/")
        req.user = self.customer
        self.assertEqual(_CustomerCBV.as_view()(req).status_code, 200)
        with self.assertRaisesMessage(Exception, ""):
            _WorkerCBV.as_view()(req)
        with self.assertRaisesMessage(Exception, ""):
            _AdminCBV.as_view()(req)
