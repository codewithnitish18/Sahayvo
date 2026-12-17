import secrets
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError

from apps.accounts.models import phone_validator

from .storage import private_media_storage

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_WORK_SAMPLES_PER_WORKER = 6


def validate_file_size_5mb(file_obj) -> None:
    if file_obj and file_obj.size > MAX_UPLOAD_BYTES:
        raise ValidationError("File size must be 5 MB or less.")


def validate_work_sample_image(file_obj) -> None:
    if not file_obj:
        return
    ext = Path(file_obj.name).suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise ValidationError("Upload a JPG, PNG, or WebP image.")
    try:
        pos = file_obj.tell()
        img = Image.open(file_obj)
        img.verify()
        if img.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValidationError("Upload a valid JPG, PNG, or WebP image.")
        file_obj.seek(pos)
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Uploaded file is not a valid image.")


def validate_verification_doc(file_obj) -> None:
    if not file_obj:
        return
    ext = Path(file_obj.name).suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".pdf"}:
        raise ValidationError("Upload a JPG, PNG, or PDF document.")
    pos = file_obj.tell()
    if ext == ".pdf":
        header = file_obj.read(4)
        file_obj.seek(pos)
        if header != b"%PDF":
            raise ValidationError("Uploaded file is not a valid PDF document.")
        return
    try:
        img = Image.open(file_obj)
        img.verify()
        if img.format not in {"JPEG", "PNG"}:
            raise ValidationError("Upload a valid JPG or PNG image.")
        file_obj.seek(pos)
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Uploaded file is not a valid image.")


class VerificationStatus(models.TextChoices):
    UNSUBMITTED = "unsubmitted", "Not Submitted"
    PENDING = "pending", "Under Review"
    VERIFIED = "verified", "ID Verified"
    REJECTED = "rejected", "Needs Re-upload"


class WorkerProfileQuerySet(models.QuerySet):
    def listed(self):
        """Profiles complete enough to appear in public hyperlocal search."""
        return (
            self.filter(
                is_active=True,
                user__is_active=True,
                services__isnull=False,
                localities__isnull=False,
            )
            .exclude(display_name="")
            .distinct()
        )


class WorkerProfile(models.Model):
    """Public specialist profile linked 1-to-1 with a Sahayvo user account."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="worker_profile",
    )
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    display_name = models.CharField(max_length=120)
    bio = models.TextField(max_length=600, blank=True)
    profile_photo = models.ImageField(
        upload_to="workers/",
        blank=True,
        validators=[validate_work_sample_image, validate_file_size_5mb],
    )
    phone_number = models.CharField(max_length=15, blank=True, validators=[phone_validator])
    whatsapp_number = models.CharField(max_length=15, blank=True, validators=[phone_validator])

    services = models.ManyToManyField(
        "services.ServiceCategory",
        related_name="workers",
        blank=True,
    )
    localities = models.ManyToManyField(
        "services.Locality",
        related_name="workers",
        blank=True,
    )

    years_experience = models.PositiveSmallIntegerField(default=0)
    starting_visit_charge = models.PositiveIntegerField(
        default=199,
        help_text="Indicative starting visit charge in INR (₹).",
    )
    is_available_today = models.BooleanField(default=True)

    certification_title = models.CharField(
        max_length=100,
        blank=True,
        help_text="Optional credential such as 'ITI Electrician' (never required).",
    )

    verification_status = models.CharField(
        max_length=15,
        choices=VerificationStatus.choices,
        default=VerificationStatus.UNSUBMITTED,
        db_index=True,
    )
    verification_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_workers",
    )
    verification_reviewed_at = models.DateTimeField(null=True, blank=True)
    verification_note = models.CharField(max_length=255, blank=True)

    completed_bookings_count = models.PositiveIntegerField(default=0)
    trust_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        default=None,
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = WorkerProfileQuerySet.as_manager()

    class Meta:
        ordering = ["-is_available_today", "display_name"]

    def __str__(self) -> str:
        return self.display_name or str(self.user)

    def _generate_unique_slug(self) -> str:
        base = slugify(self.display_name or self.user.get_full_name() or "worker")[:95] or "worker"
        for _ in range(10):
            candidate = f"{base}-{secrets.token_hex(2)}"
            if not WorkerProfile.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                return candidate
        return f"{base}-{secrets.token_hex(4)}"

    def save(self, *args, **kwargs):
        if not self.display_name and self.user_id:
            self.display_name = self.user.get_full_name() or self.user.first_name
        if not self.slug:
            self.slug = self._generate_unique_slug()
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("workers:detail", kwargs={"slug": self.slug})

    @property
    def is_verified(self) -> bool:
        return self.verification_status == VerificationStatus.VERIFIED

    @property
    def initials(self) -> str:
        parts = (self.display_name or "").split()
        if len(parts) >= 2:
            return (parts[0][:1] + parts[1][:1]).upper()
        if parts:
            return parts[0][:2].upper()
        return self.user.initials

    @property
    def completion_checklist(self) -> list[dict]:
        has_basics = bool(self.display_name and self.services.exists())
        has_sectors = self.localities.exists()
        has_samples = self.work_samples.exists()
        has_id = self.verification_status in {
            VerificationStatus.PENDING,
            VerificationStatus.VERIFIED,
        }
        return [
            {
                "label": "Basic info & services",
                "done": has_basics,
                "required": True,
            },
            {
                "label": "Choose your sectors",
                "done": has_sectors,
                "required": True,
            },
            {
                "label": "Optional work photos",
                "done": has_samples,
                "required": False,
            },
            {
                "label": "Submit ID for Verified badge",
                "done": has_id,
                "required": False,
            },
        ]

    @property
    def is_listed(self) -> bool:
        return bool(
            self.is_active
            and self.user.is_active
            and self.display_name
            and self.services.exists()
            and self.localities.exists()
        )


class WorkSample(models.Model):
    """Proof-of-work job photograph uploaded by a worker (max 6 per worker)."""

    worker = models.ForeignKey(
        WorkerProfile,
        on_delete=models.CASCADE,
        related_name="work_samples",
    )
    image = models.ImageField(
        upload_to="work_samples/",
        validators=[validate_work_sample_image, validate_file_size_5mb],
    )
    caption = models.CharField(max_length=140)
    service = models.ForeignKey(
        "services.ServiceCategory",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="work_samples",
    )
    locality = models.ForeignKey(
        "services.Locality",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="work_samples",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.worker} – {self.caption[:40]}"

    def clean(self) -> None:
        super().clean()
        if self.pk is None and self.worker_id:
            existing = WorkSample.objects.filter(worker_id=self.worker_id).count()
            if existing >= MAX_WORK_SAMPLES_PER_WORKER:
                raise ValidationError(
                    f"You can upload up to {MAX_WORK_SAMPLES_PER_WORKER} work photos. Delete one to add another."
                )


class VerificationDocument(models.Model):
    """Private identity verification document stored strictly in media/private/."""

    class DocumentType(models.TextChoices):
        AADHAAR = "aadhaar", "Aadhaar Card"
        PAN = "pan", "PAN Card"
        VOTER_ID = "voter_id", "Voter ID"
        DRIVING_LICENSE = "driving_license", "Driving License"

    worker = models.ForeignKey(
        WorkerProfile,
        on_delete=models.CASCADE,
        related_name="verification_documents",
    )
    document_type = models.CharField(max_length=20, choices=DocumentType.choices)
    document_file = models.FileField(
        storage=private_media_storage,
        upload_to="verification_docs/%Y/%m/",
        validators=[validate_verification_doc, validate_file_size_5mb],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"{self.worker} ({self.get_document_type_display()})"
