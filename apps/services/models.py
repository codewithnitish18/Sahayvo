from django.db import models
from django.urls import reverse


class ServiceCategory(models.Model):
    """A category of local service, e.g. Plumbing or Electrical."""

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    icon = models.CharField(
        max_length=40,
        default="wrench",
        help_text="Icon identifier used by the Sahayvo UI.",
    )
    description = models.CharField(max_length=200, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "service categories"

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("workers:search") + f"?service={self.slug}"


class City(models.Model):
    """A city where Sahayvo operates, enabling multi-city expansion."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    state = models.CharField(max_length=80, default="Uttar Pradesh")
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "cities"

    def __str__(self) -> str:
        return f"{self.name}, {self.state}"


class Locality(models.Model):
    """A hyperlocal sector or neighborhood within a City."""

    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="localities")
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80)
    pincode = models.CharField(max_length=6, blank=True)
    zone = models.CharField(max_length=80, db_index=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["city__display_order", "display_order", "name"]
        verbose_name_plural = "localities"
        constraints = [
            models.UniqueConstraint(fields=["city", "slug"], name="uq_city_locality_slug")
        ]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("workers:search") + f"?locality={self.slug}"
