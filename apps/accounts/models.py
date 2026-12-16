from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models

phone_validator = RegexValidator(
    r"^[6-9]\d{9}$",
    "Enter a valid 10-digit Indian mobile number (without +91).",
)


class Role(models.TextChoices):
    CUSTOMER = "customer", "Customer"
    WORKER = "worker", "Service provider"
    ADMIN = "admin", "Administrator"


class CustomUserManager(BaseUserManager):
    """Manager for a custom user model that authenticates with email."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if not extra.get("is_staff") or not extra.get("is_superuser"):
            raise ValueError("Superuser must have is_staff=True and is_superuser=True.")
        user = self._create_user(email, password, **extra)
        UserRole.objects.get_or_create(user=user, role=Role.ADMIN)
        return user


class CustomUser(AbstractUser):
    """
    Single Sahayvo account per person.
    One account can hold both Customer and Service Provider roles via UserRole.
    """

    username = None
    email = models.EmailField("email address", unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=15, blank=True, validators=[phone_validator])
    locality = models.ForeignKey(
        "services.ServiceArea",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="residents",
        help_text="Default Greater Noida locality used for service recommendations.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    objects = CustomUserManager()

    class Meta:
        ordering = ["first_name", "last_name"]
        verbose_name = "user"
        verbose_name_plural = "users"

    def __str__(self) -> str:
        return self.get_full_name() or self.email

    @property
    def role_set(self) -> set[str]:
        if not hasattr(self, "_role_cache"):
            self._role_cache = (
                set(self.roles.values_list("role", flat=True)) if self.pk else set()
            )
        return self._role_cache

    def has_role(self, role: str) -> bool:
        if role == Role.ADMIN:
            return self.is_staff
        return role in self.role_set

    def has_any_role(self, *roles: str) -> bool:
        return any(self.has_role(r) for r in roles)

    def add_role(self, role: str) -> None:
        UserRole.objects.get_or_create(user=self, role=role)
        if hasattr(self, "_role_cache"):
            del self._role_cache

    @property
    def is_customer(self) -> bool:
        return self.has_role(Role.CUSTOMER)

    @property
    def is_worker(self) -> bool:
        return self.has_role(Role.WORKER)

    @property
    def is_platform_admin(self) -> bool:
        return self.is_staff

    @property
    def initials(self) -> str:
        parts = [self.first_name[:1], self.last_name[:1]]
        return "".join(p for p in parts if p).upper() or self.email[:1].upper()


class UserRole(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="roles")
    role = models.CharField(max_length=10, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "role"], name="uq_user_role")]
        ordering = ["user_id", "role"]

    def __str__(self) -> str:
        return f"{self.user} - {self.get_role_display()}"


class Notification(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=255)
    link = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"], name="idx_notif_user_read")]

    def __str__(self) -> str:
        return f"To {self.user}: {self.message[:40]}"
