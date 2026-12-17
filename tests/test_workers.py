import io
import shutil
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.accounts.models import Notification, Role
from apps.services.models import Locality, ServiceCategory
from apps.workers.models import (
    MAX_WORK_SAMPLES_PER_WORKER,
    VerificationDocument,
    VerificationStatus,
    WorkerProfile,
    WorkSample,
)

User = get_user_model()
PASSWORD = "StrongPass!123"


def make_image_bytes(fmt="PNG", size=(20, 20), color=(200, 75, 49)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    buf.seek(0)
    return buf.getvalue()


class WorkerOnboardingAndDirectoryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp_media = tempfile.mkdtemp(prefix="sahayvo_test_media_")
        cls._public_media = str(Path(cls._tmp_media) / "public")
        cls._private_media = str(Path(cls._tmp_media) / "private")
        Path(cls._public_media).mkdir(parents=True, exist_ok=True)
        Path(cls._private_media).mkdir(parents=True, exist_ok=True)
        cls._override = override_settings(
            MEDIA_ROOT=cls._public_media,
            PRIVATE_MEDIA_ROOT=cls._private_media,
        )
        cls._override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        shutil.rmtree(cls._tmp_media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        call_command("seed_locations")
        call_command("seed_services")

        self.alpha1 = Locality.objects.get(slug="alpha-1")
        self.alpha2 = Locality.objects.get(slug="alpha-2")
        self.electrician = ServiceCategory.objects.get(slug="electrical")
        self.plumber = ServiceCategory.objects.get(slug="plumbing")

        self.worker_user = User.objects.create_user(
            email="rajesh@sahayvo.test", password=PASSWORD, first_name="Rajesh", last_name="Kumar"
        )
        self.worker_user.add_role(Role.WORKER)
        self.worker_profile = WorkerProfile.objects.create(
            user=self.worker_user,
            display_name="Rajesh Kumar",
            phone_number="9811001101",
            starting_visit_charge=199,
            years_experience=8,
        )
        self.worker_profile.services.add(self.electrician)
        self.worker_profile.localities.add(self.alpha1)

        self.other_worker_user = User.objects.create_user(
            email="suresh@sahayvo.test", password=PASSWORD, first_name="Suresh", last_name="Verma"
        )
        self.other_worker_user.add_role(Role.WORKER)
        self.other_profile = WorkerProfile.objects.create(
            user=self.other_worker_user,
            display_name="Suresh Verma",
            phone_number="9811001102",
            starting_visit_charge=249,
        )
        self.other_profile.services.add(self.plumber)
        self.other_profile.localities.add(self.alpha2)

        self.customer_user = User.objects.create_user(
            email="cust@sahayvo.test", password=PASSWORD, first_name="Ananya"
        )
        self.customer_user.add_role(Role.CUSTOMER)

        self.admin_user = User.objects.create_superuser(
            email="admin@sahayvo.test", password=PASSWORD, first_name="Admin"
        )

    def test_worker_onboarding_edit_and_role_protection(self):
        # Customer cannot access worker dashboard or edit profile
        self.client.force_login(self.customer_user)
        self.assertEqual(self.client.get(reverse("workers:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("workers:edit_profile")).status_code, 403)

        # Worker updates profile, services, and sectors
        self.client.force_login(self.worker_user)
        resp = self.client.post(
            reverse("workers:edit_profile"),
            {
                "display_name": "Rajesh Kumar Electricals",
                "bio": "Wiring and MCB specialist",
                "phone_number": "9811001101",
                "whatsapp_number": "",
                "years_experience": 10,
                "starting_visit_charge": 249,
                "certification_title": "ITI Electrician",
                "services": [self.electrician.pk],
                "localities": [self.alpha1.pk],
                "is_available_today": "on",
            },
        )
        self.assertRedirects(resp, reverse("workers:dashboard"), fetch_redirect_response=False)
        self.worker_profile.refresh_from_db()
        self.assertEqual(self.worker_profile.display_name, "Rajesh Kumar Electricals")
        self.assertEqual(self.worker_profile.starting_visit_charge, 249)
        self.assertEqual(self.worker_profile.certification_title, "ITI Electrician")
        self.assertTrue("-" in self.worker_profile.slug)

        # HTMX availability toggle flips status
        hx = self.client.post(reverse("workers:toggle_availability"), HTTP_HX_REQUEST="true")
        self.assertEqual(hx.status_code, 200)
        self.worker_profile.refresh_from_db()
        self.assertFalse(self.worker_profile.is_available_today)
        self.assertContains(hx, "Available Today: OFF")

    def test_work_sample_upload_validation_max_limit_and_delete_isolation(self):
        self.client.force_login(self.worker_user)

        # Reject invalid text file masquerading as JPG
        bad_file = SimpleUploadedFile("fake.jpg", b"not-an-image", content_type="image/jpeg")
        resp = self.client.post(
            reverse("workers:upload_sample"),
            {"image": bad_file, "caption": "Invalid photo"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.worker_profile.work_samples.count(), 0)

        # Reject > 5 MB file via validator
        oversized = SimpleUploadedFile("huge.png", b"x" * (5 * 1024 * 1024 + 10), content_type="image/png")
        sample_too_big = WorkSample(worker=self.worker_profile, image=oversized, caption="Too large")
        with self.assertRaises(ValidationError):
            sample_too_big.full_clean()

        # Upload up to MAX_WORK_SAMPLES_PER_WORKER (6) valid photos
        png_bytes = make_image_bytes("PNG")
        for i in range(MAX_WORK_SAMPLES_PER_WORKER):
            up = SimpleUploadedFile(f"sample_{i}.png", png_bytes, content_type="image/png")
            r = self.client.post(
                reverse("workers:upload_sample"),
                {"image": up, "caption": f"Job {i + 1}", "service": self.electrician.pk},
                HTTP_HX_REQUEST="true",
            )
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.worker_profile.work_samples.count(), MAX_WORK_SAMPLES_PER_WORKER)

        # 7th upload is rejected
        up7 = SimpleUploadedFile("sample_7.png", png_bytes, content_type="image/png")
        r7 = self.client.post(
            reverse("workers:upload_sample"),
            {"image": up7, "caption": "Job 7"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(r7.status_code, 200)
        self.assertEqual(self.worker_profile.work_samples.count(), MAX_WORK_SAMPLES_PER_WORKER)

        # Another worker cannot delete worker A's work sample
        sample = self.worker_profile.work_samples.first()
        self.client.force_login(self.other_worker_user)
        del_resp = self.client.post(reverse("workers:delete_sample", args=[sample.pk]))
        self.assertEqual(del_resp.status_code, 404)
        self.assertTrue(WorkSample.objects.filter(pk=sample.pk).exists())

        # Owning worker can delete it
        self.client.force_login(self.worker_user)
        del_ok = self.client.post(
            reverse("workers:delete_sample", args=[sample.pk]), HTTP_HX_REQUEST="true"
        )
        self.assertEqual(del_ok.status_code, 200)
        self.assertFalse(WorkSample.objects.filter(pk=sample.pk).exists())

    def test_private_verification_doc_storage_and_access_control(self):
        self.client.force_login(self.worker_user)
        pdf_file = SimpleUploadedFile("aadhaar.pdf", b"%PDF-1.4\n1 0 obj\n%%EOF", content_type="application/pdf")
        resp = self.client.post(
            reverse("workers:upload_verification"),
            {"document_type": VerificationDocument.DocumentType.AADHAAR, "document_file": pdf_file},
        )
        self.assertRedirects(resp, reverse("workers:dashboard"), fetch_redirect_response=False)

        self.worker_profile.refresh_from_db()
        self.assertEqual(self.worker_profile.verification_status, VerificationStatus.PENDING)
        doc = self.worker_profile.verification_documents.first()
        self.assertIsNotNone(doc)

        # Stored strictly inside PRIVATE_MEDIA_ROOT, never MEDIA_ROOT, with no public .url
        doc_path = Path(doc.document_file.path).resolve()
        self.assertIn(Path(self._private_media).resolve(), doc_path.parents)
        self.assertNotIn(Path(self._public_media).resolve(), doc_path.parents)
        with self.assertRaises(ValueError):
            _ = doc.document_file.url

        protected_url = reverse("workers:verification_doc", args=[doc.pk])

        # Anonymous visitor redirected to login
        self.client.logout()
        anon_resp = self.client.get(protected_url)
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), anon_resp.headers["Location"])

        # Another worker or customer gets 403 Forbidden
        self.client.force_login(self.other_worker_user)
        self.assertEqual(self.client.get(protected_url).status_code, 403)
        self.client.force_login(self.customer_user)
        self.assertEqual(self.client.get(protected_url).status_code, 403)

        # Owning worker and staff admin can stream the document
        self.client.force_login(self.worker_user)
        owner_resp = self.client.get(protected_url)
        self.assertEqual(owner_resp.status_code, 200)
        self.assertIn(b"%PDF-1.4", b"".join(owner_resp.streaming_content))
        for closer in owner_resp._resource_closers:
            closer()

        self.client.force_login(self.admin_user)
        admin_resp = self.client.get(protected_url)
        self.assertEqual(admin_resp.status_code, 200)
        self.assertIn(b"%PDF-1.4", b"".join(admin_resp.streaming_content))
        for closer in admin_resp._resource_closers:
            closer()

    def test_admin_verification_approval_updates_status_and_notifies_worker(self):
        self.worker_profile.verification_status = VerificationStatus.PENDING
        self.worker_profile.save(update_fields=["verification_status"])

        # Non-staff user blocked from verification queue
        self.client.force_login(self.worker_user)
        self.assertEqual(self.client.get(reverse("workers:admin_verification_queue")).status_code, 403)

        # Staff approves worker verification
        self.client.force_login(self.admin_user)
        resp = self.client.post(
            reverse("workers:admin_verification_decision", args=[self.worker_profile.pk]),
            {"decision": "verified", "note": "ID checked"},
        )
        self.assertRedirects(
            resp, reverse("workers:admin_verification_queue"), fetch_redirect_response=False
        )

        self.worker_profile.refresh_from_db()
        self.assertEqual(self.worker_profile.verification_status, VerificationStatus.VERIFIED)
        self.assertEqual(self.worker_profile.verification_reviewed_by, self.admin_user)
        self.assertIsNotNone(self.worker_profile.verification_reviewed_at)
        self.assertTrue(
            Notification.objects.filter(
                user=self.worker_user, message__icontains="ID verification is approved"
            ).exists()
        )

    def test_hyperlocal_search_separates_alpha1_and_alpha2_and_shows_newcomer_badge(self):
        # Verify Rajesh (Alpha 1) vs Suresh (Alpha 2)
        resp_alpha1 = self.client.get(reverse("workers:search"), {"locality": "alpha-1"})
        self.assertEqual(resp_alpha1.status_code, 200)
        self.assertContains(resp_alpha1, "Rajesh Kumar")
        self.assertNotContains(resp_alpha1, "Suresh Verma")
        self.assertContains(resp_alpha1, "New on Sahayvo")
        self.assertNotContains(resp_alpha1, "0/100")

        resp_alpha2 = self.client.get(reverse("workers:search"), {"locality": "alpha-2"})
        self.assertEqual(resp_alpha2.status_code, 200)
        self.assertContains(resp_alpha2, "Suresh Verma")
        self.assertNotContains(resp_alpha2, "Rajesh Kumar")

        # Verified-only filter excludes unverified workers
        resp_verified = self.client.get(
            reverse("workers:search"), {"locality": "alpha-1", "verified_only": "1"}
        )
        self.assertNotContains(resp_verified, "Rajesh Kumar")
        self.assertContains(resp_verified, "No workers listed in Alpha 1 yet")

        # Public worker detail page renders cleanly
        detail_resp = self.client.get(self.worker_profile.get_absolute_url())
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Rajesh Kumar")
        self.assertContains(detail_resp, "Request a Booking")
