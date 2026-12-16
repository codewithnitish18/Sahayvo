from django.contrib import admin

from .models import ServiceArea, ServiceCategory


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    list_filter = ("is_active",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "description")


@admin.register(ServiceArea)
class ServiceAreaAdmin(admin.ModelAdmin):
    list_display = ("name", "zone", "city", "pincode", "is_active")
    list_filter = ("zone", "city", "is_active")
    search_fields = ("name", "zone", "pincode")
