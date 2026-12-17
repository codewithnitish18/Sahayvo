from django import forms

from apps.accounts.forms import INPUT_CLASSES
from apps.services.models import Locality, ServiceCategory

from .models import (
    MAX_WORK_SAMPLES_PER_WORKER,
    VerificationDocument,
    WorkerProfile,
    WorkSample,
)

FILE_INPUT_CLASSES = (
    "block w-full text-xs text-[var(--sv-muted)] "
    "file:mr-3 file:py-2 file:px-3.5 file:rounded-xl file:border file:border-[var(--sv-line-strong)] "
    "file:text-xs file:font-semibold file:bg-[var(--sv-surface-sunken)] file:text-[var(--sv-ink)] "
    "hover:file:border-[var(--sv-accent)] cursor-pointer"
)


class WorkerProfileForm(forms.ModelForm):
    services = forms.ModelMultipleChoiceField(
        queryset=ServiceCategory.objects.filter(is_active=True),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Services you offer",
    )
    localities = forms.ModelMultipleChoiceField(
        queryset=Locality.objects.filter(is_active=True, city__is_active=True).select_related("city"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Greater Noida sectors you cover",
    )

    class Meta:
        model = WorkerProfile
        fields = (
            "display_name",
            "bio",
            "profile_photo",
            "phone_number",
            "whatsapp_number",
            "years_experience",
            "starting_visit_charge",
            "certification_title",
            "services",
            "localities",
            "is_available_today",
        )
        widgets = {
            "display_name": forms.TextInput(attrs={"placeholder": "e.g. Rajesh Kumar"}),
            "bio": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Tell homeowners briefly about the work you do and your hands-on experience.",
                }
            ),
            "phone_number": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "10-digit mobile"}),
            "whatsapp_number": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "Optional WhatsApp"}),
            "years_experience": forms.NumberInput(attrs={"min": 0, "max": 60}),
            "starting_visit_charge": forms.NumberInput(attrs={"min": 0, "step": 10}),
            "certification_title": forms.TextInput(
                attrs={"placeholder": "Optional, e.g. ITI Electrician (not required)"}
            ),
        }
        labels = {
            "display_name": "Full name or trade name",
            "bio": "Short introduction",
            "profile_photo": "Profile photo (optional)",
            "phone_number": "Contact mobile",
            "whatsapp_number": "WhatsApp number (optional)",
            "years_experience": "Years of experience",
            "starting_visit_charge": "Starting visit charge (₹)",
            "certification_title": "Optional certificate / ITI",
            "is_available_today": "Available for jobs today",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in ("services", "localities", "is_available_today"):
                continue
            if name == "profile_photo":
                field.widget.attrs["class"] = FILE_INPUT_CLASSES
            else:
                existing = field.widget.attrs.get("class", "")
                field.widget.attrs["class"] = f"{existing} {INPUT_CLASSES}".strip()


class WorkSampleForm(forms.ModelForm):
    service = forms.ModelChoiceField(
        queryset=ServiceCategory.objects.filter(is_active=True),
        required=False,
        empty_label="Related trade (optional)",
    )
    locality = forms.ModelChoiceField(
        queryset=Locality.objects.filter(is_active=True, city__is_active=True).select_related("city"),
        required=False,
        empty_label="Sector (optional)",
    )

    class Meta:
        model = WorkSample
        fields = ("image", "caption", "service", "locality")
        widgets = {
            "caption": forms.TextInput(attrs={"placeholder": "e.g. Ceiling fan & inverter wiring"}),
        }
        labels = {
            "image": "Job photo (JPG, PNG, or WebP, max 5 MB)",
            "caption": "What did you do in this photo?",
        }

    def __init__(self, *args, worker: WorkerProfile | None = None, **kwargs):
        self.worker = worker
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "image":
                field.widget.attrs["class"] = FILE_INPUT_CLASSES
                field.widget.attrs["accept"] = ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            else:
                field.widget.attrs["class"] = INPUT_CLASSES

    def clean(self):
        cleaned = super().clean()
        if self.worker is not None:
            if self.worker.work_samples.count() >= MAX_WORK_SAMPLES_PER_WORKER:
                raise forms.ValidationError(
                    f"You can upload up to {MAX_WORK_SAMPLES_PER_WORKER} work photos. Delete one to add another."
                )
        return cleaned


class VerificationDocumentForm(forms.ModelForm):
    class Meta:
        model = VerificationDocument
        fields = ("document_type", "document_file")
        labels = {
            "document_type": "ID document type",
            "document_file": "Upload ID file (JPG, PNG, or PDF, max 5 MB)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["document_type"].widget.attrs["class"] = INPUT_CLASSES
        self.fields["document_file"].widget.attrs["class"] = FILE_INPUT_CLASSES
        self.fields["document_file"].widget.attrs["accept"] = ".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"


class VerificationDecisionForm(forms.Form):
    decision = forms.ChoiceField(
        choices=[("verified", "Approve"), ("rejected", "Reject")],
    )
    note = forms.CharField(
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={"placeholder": "Optional note to worker", "class": INPUT_CLASSES}),
    )
