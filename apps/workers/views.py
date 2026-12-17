from collections import OrderedDict
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Case, IntegerField, Q, Value, When
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.decorators import admin_required, worker_required
from apps.accounts.notifications import notify, notify_admins
from apps.services.models import Locality, ServiceCategory

from .forms import (
    VerificationDecisionForm,
    VerificationDocumentForm,
    WorkerProfileForm,
    WorkSampleForm,
)
from .models import (
    MAX_WORK_SAMPLES_PER_WORKER,
    VerificationDocument,
    VerificationStatus,
    WorkerProfile,
    WorkSample,
)


def _get_or_create_profile(user) -> WorkerProfile:
    profile, _ = WorkerProfile.objects.get_or_create(
        user=user,
        defaults={
            "display_name": user.get_full_name() or user.first_name or "Worker",
            "phone_number": user.phone or "",
        },
    )
    return profile


def _group_localities_by_zone():
    grouped = OrderedDict()
    for loc in Locality.objects.filter(is_active=True, city__is_active=True).select_related("city"):
        grouped.setdefault(loc.zone, []).append(loc)
    return list(grouped.items())


def search(request):
    """Public hyperlocal Find Workers directory with HTMX live filtering."""
    service_slug = (request.GET.get("service") or request.GET.get("category") or "").strip()
    locality_slug = (request.GET.get("locality") or request.GET.get("area") or "").strip()
    q = (request.GET.get("q") or "").strip()
    verified_only = request.GET.get("verified_only") in {"1", "true", "on"}
    available_today = request.GET.get("available_today") in {"1", "true", "on"}

    qs = (
        WorkerProfile.objects.listed()
        .select_related("user")
        .prefetch_related("services", "localities", "work_samples")
    )

    if service_slug:
        qs = qs.filter(services__slug=service_slug)
    if locality_slug:
        qs = qs.filter(localities__slug=locality_slug)
    if verified_only:
        qs = qs.filter(verification_status=VerificationStatus.VERIFIED)
    if available_today:
        qs = qs.filter(is_available_today=True)
    if q:
        qs = qs.filter(
            Q(display_name__icontains=q)
            | Q(bio__icontains=q)
            | Q(services__name__icontains=q)
            | Q(certification_title__icontains=q)
        )

    qs = qs.annotate(
        verified_rank=Case(
            When(verification_status=VerificationStatus.VERIFIED, then=Value(0)),
            default=Value(1),
            output_field=IntegerField(),
        )
    ).order_by("verified_rank", "-is_available_today", "display_name").distinct()

    selected_service = (
        ServiceCategory.objects.filter(slug=service_slug, is_active=True).first()
        if service_slug
        else None
    )
    selected_locality = (
        Locality.objects.filter(slug=locality_slug, is_active=True).first()
        if locality_slug
        else None
    )

    context = {
        "workers": list(qs),
        "categories": ServiceCategory.objects.filter(is_active=True),
        "localities": Locality.objects.filter(is_active=True, city__is_active=True).select_related("city"),
        "selected_service": selected_service,
        "selected_locality": selected_locality,
        "filters": {
            "service": service_slug,
            "locality": locality_slug,
            "q": q,
            "verified_only": verified_only,
            "available_today": available_today,
        },
    }

    if request.headers.get("HX-Request") == "true":
        return render(request, "workers/partials/search_results.html", context)
    return render(request, "workers/search.html", context)


def detail(request, slug: str):
    """Public worker profile page."""
    worker = get_object_or_404(
        WorkerProfile.objects.select_related("user").prefetch_related(
            "services", "localities", "work_samples__service", "work_samples__locality"
        ),
        slug=slug,
        is_active=True,
        user__is_active=True,
    )
    return render(
        request,
        "workers/detail.html",
        {
            "worker": worker,
            "samples": list(worker.work_samples.all()),
        },
    )


@worker_required
def dashboard(request):
    """Worker dashboard with completion checklist, availability switch, and ID status."""
    profile = _get_or_create_profile(request.user)
    samples = list(profile.work_samples.select_related("service", "locality"))
    latest_doc = profile.verification_documents.first()
    return render(
        request,
        "workers/dashboard.html",
        {
            "profile": profile,
            "samples": samples,
            "latest_doc": latest_doc,
            "checklist": profile.completion_checklist,
            "sample_form": WorkSampleForm(worker=profile),
            "verification_form": VerificationDocumentForm(),
            "max_samples": MAX_WORK_SAMPLES_PER_WORKER,
        },
    )


@worker_required
def edit_profile(request):
    """Worker onboarding & profile setup page."""
    profile = _get_or_create_profile(request.user)
    form = WorkerProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your worker profile has been saved.")
        return redirect("workers:dashboard")

    selected_locality_ids = set(
        str(val)
        for val in (
            request.POST.getlist("localities")
            if request.method == "POST"
            else profile.localities.values_list("pk", flat=True)
        )
    )
    selected_service_ids = set(
        str(val)
        for val in (
            request.POST.getlist("services")
            if request.method == "POST"
            else profile.services.values_list("pk", flat=True)
        )
    )

    return render(
        request,
        "workers/edit_profile.html",
        {
            "profile": profile,
            "form": form,
            "localities_by_zone": _group_localities_by_zone(),
            "selected_locality_ids": selected_locality_ids,
            "selected_service_ids": selected_service_ids,
            "samples": list(profile.work_samples.select_related("service", "locality")),
            "sample_form": WorkSampleForm(worker=profile),
            "verification_form": VerificationDocumentForm(),
            "latest_doc": profile.verification_documents.first(),
            "max_samples": MAX_WORK_SAMPLES_PER_WORKER,
        },
    )


@worker_required
@require_POST
def toggle_availability(request):
    """Quick HTMX/POST toggle for 'Available Today' status."""
    profile = _get_or_create_profile(request.user)
    profile.is_available_today = not profile.is_available_today
    profile.save(update_fields=["is_available_today", "updated_at"])

    if request.headers.get("HX-Request") == "true":
        return render(request, "workers/partials/availability_toggle.html", {"profile": profile})

    state = "available today" if profile.is_available_today else "marked unavailable"
    messages.success(request, f"Your status is now {state}.")
    return redirect("workers:dashboard")


@worker_required
@require_POST
def upload_sample(request):
    """HTMX-enabled Proof-of-Work photo upload."""
    profile = _get_or_create_profile(request.user)
    form = WorkSampleForm(request.POST, request.FILES, worker=profile)
    if form.is_valid():
        sample = form.save(commit=False)
        sample.worker = profile
        sample.save()
        if request.headers.get("HX-Request") == "true":
            return render(
                request,
                "workers/partials/work_samples_manager.html",
                {
                    "profile": profile,
                    "samples": list(profile.work_samples.select_related("service", "locality")),
                    "sample_form": WorkSampleForm(worker=profile),
                    "max_samples": MAX_WORK_SAMPLES_PER_WORKER,
                    "upload_success": "Work photo added to your gallery.",
                },
            )
        messages.success(request, "Work photo added to your gallery.")
        return redirect("workers:edit_profile")

    if request.headers.get("HX-Request") == "true":
        return render(
            request,
            "workers/partials/work_samples_manager.html",
            {
                "profile": profile,
                "samples": list(profile.work_samples.select_related("service", "locality")),
                "sample_form": form,
                "max_samples": MAX_WORK_SAMPLES_PER_WORKER,
            },
        )
    for errors in form.errors.values():
        for err in errors:
            messages.error(request, err)
    return redirect("workers:edit_profile")


@worker_required
@require_POST
def delete_sample(request, sample_id: int):
    """Delete a worker's own Proof-of-Work photo."""
    profile = _get_or_create_profile(request.user)
    sample = get_object_or_404(WorkSample, pk=sample_id, worker=profile)
    if sample.image:
        sample.image.delete(save=False)
    sample.delete()

    if request.headers.get("HX-Request") == "true":
        return render(
            request,
            "workers/partials/work_samples_manager.html",
            {
                "profile": profile,
                "samples": list(profile.work_samples.select_related("service", "locality")),
                "sample_form": WorkSampleForm(worker=profile),
                "max_samples": MAX_WORK_SAMPLES_PER_WORKER,
            },
        )
    messages.success(request, "Work photo removed.")
    return redirect("workers:edit_profile")


@worker_required
@require_POST
def upload_verification(request):
    """Upload a private ID verification document and queue it for staff review."""
    profile = _get_or_create_profile(request.user)
    form = VerificationDocumentForm(request.POST, request.FILES)
    if form.is_valid():
        doc = form.save(commit=False)
        doc.worker = profile
        doc.save()
        profile.verification_status = VerificationStatus.PENDING
        profile.verification_note = ""
        profile.save(update_fields=["verification_status", "verification_note", "updated_at"])
        notify_admins(
            f"{profile.display_name} submitted an ID verification document.",
            link=reverse("workers:admin_verification_queue"),
        )
        messages.success(request, "ID document uploaded privately. A Sahayvo admin will review it shortly.")
    else:
        for errors in form.errors.values():
            for err in errors:
                messages.error(request, err)
    return redirect("workers:dashboard")


@login_required
def serve_verification_doc(request, doc_id: int):
    """
    Stream a private VerificationDocument only to staff or the owning worker.
    Never exposed through MEDIA_URL.
    """
    doc = get_object_or_404(
        VerificationDocument.objects.select_related("worker__user"),
        pk=doc_id,
    )
    if not (request.user.is_staff or request.user == doc.worker.user):
        raise PermissionDenied

    private_root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
    doc_path = Path(doc.document_file.path).resolve()
    if private_root not in doc_path.parents or not doc_path.is_file():
        raise Http404

    return FileResponse(doc_path.open("rb"), as_attachment=False, filename=doc_path.name)


@admin_required
def admin_verification_queue(request):
    """Staff-only queue for reviewing worker identity documents."""
    pending_profiles = (
        WorkerProfile.objects.filter(
            verification_status__in=[VerificationStatus.PENDING, VerificationStatus.REJECTED]
        )
        .select_related("user")
        .prefetch_related("verification_documents", "services")
        .order_by("verification_status", "-updated_at")
    )
    verified_profiles = (
        WorkerProfile.objects.filter(verification_status=VerificationStatus.VERIFIED)
        .select_related("user", "verification_reviewed_by")
        .order_by("-verification_reviewed_at")[:10]
    )
    return render(
        request,
        "workers/admin_verification.html",
        {
            "pending_profiles": pending_profiles,
            "verified_profiles": verified_profiles,
        },
    )


@admin_required
@require_POST
def admin_verification_decision(request, profile_id: int):
    """Approve or reject a worker's ID verification and notify them in-app."""
    profile = get_object_or_404(WorkerProfile.objects.select_related("user"), pk=profile_id)
    form = VerificationDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid verification decision.")
        return redirect("workers:admin_verification_queue")

    decision = form.cleaned_data["decision"]
    note = form.cleaned_data["note"].strip()

    profile.verification_status = (
        VerificationStatus.VERIFIED if decision == "verified" else VerificationStatus.REJECTED
    )
    profile.verification_reviewed_by = request.user
    profile.verification_reviewed_at = timezone.now()
    profile.verification_note = note
    profile.save(
        update_fields=[
            "verification_status",
            "verification_reviewed_by",
            "verification_reviewed_at",
            "verification_note",
            "updated_at",
        ]
    )

    if decision == "verified":
        notify(
            profile.user,
            "Your Sahayvo ID verification is approved — your Verified badge is now live.",
            link=reverse("workers:dashboard"),
        )
        messages.success(request, f"Approved ID verification for {profile.display_name}.")
    else:
        reason = f" Reason: {note}" if note else ""
        notify(
            profile.user,
            f"Your ID document needs re-upload.{reason}",
            link=reverse("workers:edit_profile"),
        )
        messages.info(request, f"Marked verification as Needs Re-upload for {profile.display_name}.")

    return redirect("workers:admin_verification_queue")
