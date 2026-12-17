from django.contrib import admin

from .models import City, Locality, ServiceCategory


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    list_filter = ("is_active",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "description")


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "state", "display_order", "is_active")
    list_filter = ("state", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "state")


@admin.register(Locality)
class LocalityAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "zone", "city", "pincode", "display_order", "is_active")
    list_filter = ("city", "zone", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "slug", "zone", "pincode")
