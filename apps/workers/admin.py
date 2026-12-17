from django.contrib import admin, messages
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from apps.accounts.notifications import notify

from .models import VerificationDocument, VerificationStatus, WorkerProfile, WorkSample


class WorkSampleInline(admin.TabularInline):
    model = WorkSample
    extra = 0
    fields = ("caption", "service", "locality", "image", "created_at")
    readonly_fields = ("created_at",)


class VerificationDocumentInline(admin.TabularInline):
    model = VerificationDocument
    extra = 0
    fields = ("document_type", "protected_doc_link", "uploaded_at")
    readonly_fields = ("document_type", "protected_doc_link", "uploaded_at")

    @admin.display(description="Private Document")
    def protected_doc_link(self, obj):
        if not obj.pk:
            return "-"
        url = reverse("workers:verification_doc", args=[obj.pk])
        return format_html('<a href="{}" target="_blank" rel="noopener">View private ID</a>', url)


@admin.register(WorkerProfile)
class WorkerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "display_name",
        "user",
        "verification_status",
        "is_available_today",
        "starting_visit_charge",
        "completed_bookings_count",
        "is_active",
    )
    list_filter = ("verification_status", "is_available_today", "is_active", "services")
    search_fields = ("display_name", "slug", "user__email", "phone_number")
    readonly_fields = ("slug", "verification_reviewed_by", "verification_reviewed_at", "created_at", "updated_at")
    filter_horizontal = ("services", "localities")
    inlines = (WorkSampleInline, VerificationDocumentInline)
    actions = ("approve_verification", "reject_verification")

    @admin.action(description="Approve selected workers' ID verification")
    def approve_verification(self, request, queryset):
        now = timezone.now()
        count = 0
        for profile in queryset.select_related("user"):
            profile.verification_status = VerificationStatus.VERIFIED
            profile.verification_reviewed_by = request.user
            profile.verification_reviewed_at = now
            profile.save(
                update_fields=[
                    "verification_status",
                    "verification_reviewed_by",
                    "verification_reviewed_at",
                    "updated_at",
                ]
            )
            notify(
                profile.user,
                "Your Sahayvo ID verification is approved — your Verified badge is now live.",
                link=reverse("workers:dashboard"),
            )
            count += 1
        self.message_user(request, f"Approved {count} worker verification(s).", messages.SUCCESS)

    @admin.action(description="Mark selected workers as Needs Re-upload")
    def reject_verification(self, request, queryset):
        now = timezone.now()
        count = 0
        for profile in queryset.select_related("user"):
            profile.verification_status = VerificationStatus.REJECTED
            profile.verification_reviewed_by = request.user
            profile.verification_reviewed_at = now
            profile.save(
                update_fields=[
                    "verification_status",
                    "verification_reviewed_by",
                    "verification_reviewed_at",
                    "updated_at",
                ]
            )
            notify(
                profile.user,
                "Your ID document needs re-upload. Please check your worker profile.",
                link=reverse("workers:edit_profile"),
            )
            count += 1
        self.message_user(request, f"Marked {count} worker verification(s) for re-upload.", messages.INFO)


@admin.register(WorkSample)
class WorkSampleAdmin(admin.ModelAdmin):
    list_display = ("caption", "worker", "service", "locality", "created_at")
    list_filter = ("service", "locality")
    search_fields = ("caption", "worker__display_name")


@admin.register(VerificationDocument)
class VerificationDocumentAdmin(admin.ModelAdmin):
    list_display = ("worker", "document_type", "protected_doc_link", "uploaded_at")
    list_filter = ("document_type",)
    readonly_fields = ("worker", "document_type", "protected_doc_link", "uploaded_at")
    exclude = ("document_file",)

    @admin.display(description="Private Document")
    def protected_doc_link(self, obj):
        if not obj.pk:
            return "-"
        url = reverse("workers:verification_doc", args=[obj.pk])
        return format_html('<a href="{}" target="_blank" rel="noopener">Open protected file</a>', url)
