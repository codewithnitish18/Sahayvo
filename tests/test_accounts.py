from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Notification, Role, UserRole
from apps.accounts.notifications import notify, notify_admins
from apps.services.models import City, Locality

User = get_user_model()
PASSWORD = "StrongPass!123"


def registration_data(**overrides):
    data = {
        "first_name": "Riya",
        "last_name": "Sharma",
        "email": "riya@sahayvo.test",
        "phone": "9876543210",
        "locality": "",
        "role": Role.CUSTOMER,
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    data.update(overrides)
    return data


class CustomUserTests(TestCase):
    def test_create_user_normalizes_email_and_uses_email_as_username_field(self):
        user = User.objects.create_user(
            email="Aarav.Sharma@Example.COM",
            password=PASSWORD,
            first_name="Aarav",
            last_name="Sharma",
        )
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertEqual(user.email, "aarav.sharma@example.com")
        self.assertEqual(user.initials, "AS")
        self.assertTrue(user.check_password(PASSWORD))

    def test_single_account_holds_both_customer_and_worker_roles(self):
        city = City.objects.create(name="Greater Noida", slug="greater-noida")
        area = Locality.objects.create(
            city=city, name="Alpha 1", slug="alpha-1", zone="Central Sectors", pincode="201310"
        )
        user = User.objects.create_user(
            email="dual@sahayvo.test",
            password=PASSWORD,
            first_name="Rohan",
            locality=area,
        )
        user.add_role(Role.CUSTOMER)
        user.add_role(Role.WORKER)
        user.add_role(Role.WORKER)

        self.assertEqual(User.objects.filter(email="dual@sahayvo.test").count(), 1)
        self.assertEqual(UserRole.objects.filter(user=user).count(), 2)
        self.assertTrue(user.is_customer)
        self.assertTrue(user.is_worker)
        self.assertTrue(user.has_any_role(Role.CUSTOMER, Role.ADMIN))
        self.assertFalse(user.is_platform_admin)

    def test_create_superuser_assigns_admin_role(self):
        admin = User.objects.create_superuser(
            email="admin@sahayvo.test",
            password=PASSWORD,
            first_name="Platform",
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.has_role(Role.ADMIN))
        self.assertTrue(UserRole.objects.filter(user=admin, role=Role.ADMIN).exists())

    def test_phone_validator_rejects_invalid_indian_number(self):
        user = User(email="phone@sahayvo.test", first_name="Test", phone="12345")
        with self.assertRaises(ValidationError):
            user.full_clean()


class RegistrationAndAuthTests(TestCase):
    def test_register_new_customer_and_worker(self):
        city = City.objects.create(name="Greater Noida", slug="greater-noida")
        area = Locality.objects.create(
            city=city, name="Beta 1", slug="beta-1", zone="Central Sectors", pincode="201310"
        )
        resp = self.client.post(reverse("accounts:register"), registration_data(locality=area.pk))
        self.assertRedirects(resp, reverse("dashboard:customer"), fetch_redirect_response=False)

        user = User.objects.get(email="riya@sahayvo.test")
        self.assertTrue(user.has_role(Role.CUSTOMER))
        self.assertFalse(user.has_role(Role.WORKER))
        self.assertEqual(user.locality, area)
        self.assertTrue(user.notifications.exists())

        self.client.logout()
        resp = self.client.post(
            reverse("accounts:register"),
            registration_data(email="worker@sahayvo.test", role=Role.WORKER),
        )
        self.assertRedirects(resp, reverse("workers:edit_profile"), fetch_redirect_response=False)
        worker = User.objects.get(email="worker@sahayvo.test")
        self.assertTrue(worker.has_role(Role.WORKER))

    def test_register_rejects_duplicate_email_and_weak_password(self):
        User.objects.create_user(email="riya@sahayvo.test", password=PASSWORD, first_name="Riya")
        resp = self.client.post(
            reverse("accounts:register"), registration_data(email="RIYA@sahayvo.test")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("already registered", " ".join(resp.context["form"].errors.get("email", [])))
        self.assertEqual(User.objects.filter(email__iexact="riya@sahayvo.test").count(), 1)

        resp = self.client.post(
            reverse("accounts:register"),
            registration_data(email="new@sahayvo.test", password1="12345", password2="12345"),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("password2", resp.context["form"].errors)
        self.assertFalse(User.objects.filter(email="new@sahayvo.test").exists())

    def test_login_page_renders_form_and_respects_next(self):
        admin = User.objects.create_superuser(
            email="admin@sahayvo.test", password=PASSWORD, first_name="Admin"
        )
        login_url = reverse("accounts:login") + "?next=/admin-dashboard/"
        get_resp = self.client.get(login_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, "Welcome back")
        self.assertContains(get_resp, 'name="next" value="/admin-dashboard/"')
        self.assertNotContains(get_resp, 'id="hero-title"')
        self.assertNotContains(get_resp, "Listed specialists")

        post_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "ADMIN@sahayvo.test", "password": PASSWORD, "next": "/admin-dashboard/"},
        )
        self.assertRedirects(post_resp, reverse("dashboard:admin"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), admin.pk)

    def test_login_wrong_password_rejected(self):
        User.objects.create_user(email="cust@sahayvo.test", password=PASSWORD, first_name="Cust")
        resp = self.client.post(
            reverse("accounts:login"), {"username": "cust@sahayvo.test", "password": "WrongPassword!99"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("incorrect", " ".join(resp.context["form"].non_field_errors()))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_is_post_only(self):
        user = User.objects.create_user(email="cust@sahayvo.test", password=PASSWORD, first_name="Cust")
        self.client.force_login(user)

        get_resp = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_resp.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

        post_resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(post_resp, reverse("dashboard:landing"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_update_and_password_change(self):
        city = City.objects.create(name="Greater Noida", slug="greater-noida")
        area = Locality.objects.create(
            city=city, name="Gamma 1", slug="gamma-1", zone="Central Sectors", pincode="201310"
        )
        user = User.objects.create_user(email="cust@sahayvo.test", password=PASSWORD, first_name="Old")
        user.add_role(Role.CUSTOMER)
        self.client.force_login(user)

        resp = self.client.post(
            reverse("accounts:profile"),
            {"first_name": "Updated", "last_name": "Name", "phone": "9876543211", "locality": area.pk},
        )
        self.assertRedirects(resp, reverse("accounts:profile"), fetch_redirect_response=False)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Updated")
        self.assertEqual(user.locality, area)

        new_pw = "NewStrongPass!456"
        pw_resp = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PASSWORD, "new_password1": new_pw, "new_password2": new_pw},
        )
        self.assertRedirects(pw_resp, reverse("accounts:profile"), fetch_redirect_response=False)
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_pw))


class NotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="note@sahayvo.test", password=PASSWORD, first_name="Note"
        )
        self.user.add_role(Role.CUSTOMER)
        self.admin = User.objects.create_superuser(
            email="adm@sahayvo.test", password=PASSWORD, first_name="Adm"
        )

    def test_notify_and_mark_read_flows(self):
        n1 = notify(self.user, "First update", link="/dashboard/")
        n2 = notify(self.user, "Second update", link="https://evil.example/phish")
        notify_admins("Admin alert", link="/admin-dashboard/")

        self.assertEqual(Notification.objects.filter(user=self.admin, is_read=False).count(), 1)
        self.client.force_login(self.user)

        list_resp = self.client.get(reverse("accounts:notifications"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "First update")
        self.assertContains(list_resp, "2 unread notifications.")

        # HTMX mark single notification read updates item and OOB badge
        hx_resp = self.client.post(
            reverse("accounts:notification_mark_read", args=[n1.pk]),
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(hx_resp.status_code, 200)
        n1.refresh_from_db()
        self.assertTrue(n1.is_read)
        self.assertContains(hx_resp, 'id="sv-notif-badge"')

        # External unsafe link falls back to notifications list
        open_resp = self.client.get(reverse("accounts:notification_open", args=[n2.pk]))
        self.assertRedirects(open_resp, reverse("accounts:notifications"), fetch_redirect_response=False)
        n2.refresh_from_db()
        self.assertTrue(n2.is_read)

        # Mark all as read
        notify(self.user, "Third update")
        mark_all_resp = self.client.post(reverse("accounts:notifications_mark_all"))
        self.assertRedirects(mark_all_resp, reverse("accounts:notifications"), fetch_redirect_response=False)
        self.assertEqual(self.user.notifications.filter(is_read=False).count(), 0)
