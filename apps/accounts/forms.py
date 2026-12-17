from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

from apps.services.models import Locality

from .models import CustomUser, Role

INPUT_CLASSES = (
    "w-full rounded-xl px-3.5 py-2.5 text-sm "
    "bg-[var(--sv-surface-sunken)] text-[var(--sv-ink)] "
    "border border-[var(--sv-line-strong)] placeholder:text-[var(--sv-muted)] "
    "focus:outline-none focus:border-[var(--sv-accent)] focus:ring-2 focus:ring-[var(--sv-accent)]/20"
)

ROLE_CHOICES = [
    (Role.CUSTOMER, "I need services (Customer)"),
    (Role.WORKER, "I provide services (Service provider)"),
]


def _style_fields(form: forms.BaseForm) -> None:
    """Apply consistent Tailwind classes to standard form widgets."""
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, (forms.RadioSelect, forms.CheckboxInput)):
            continue
        existing = widget.attrs.get("class", "")
        widget.attrs["class"] = f"{existing} {INPUT_CLASSES}".strip()


class RegistrationForm(UserCreationForm):
    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        widget=forms.RadioSelect,
        initial=Role.CUSTOMER,
        label="I want to",
    )
    locality = forms.ModelChoiceField(
        queryset=Locality.objects.filter(is_active=True).select_related("city"),
        required=False,
        empty_label="Choose your sector / locality",
        label="Locality (optional)",
    )

    class Meta:
        model = CustomUser
        fields = ("first_name", "last_name", "email", "phone", "locality")
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name", "placeholder": "e.g. Riya"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name", "placeholder": "Optional"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}),
            "phone": forms.TextInput(
                attrs={"inputmode": "numeric", "placeholder": "10-digit mobile", "autocomplete": "tel"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_fields(self)

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered. Please log in instead.")
        return email

    def validate_unique(self) -> None:
        # Friendly error message in clean_email handles duplicate emails cleanly.
        exclude = self._get_validation_exclusions()
        exclude.add("email")
        try:
            self.instance.validate_unique(exclude=exclude)
        except forms.ValidationError as exc:
            self._update_errors(exc)


class EmailLoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={"autofocus": True, "autocomplete": "email", "placeholder": "you@example.com"}
        ),
    )

    error_messages = {
        "invalid_login": "The email or password is incorrect.",
        "inactive": "This account has been deactivated.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].widget.attrs.setdefault("placeholder", "Enter your password")
        _style_fields(self)

    def clean(self):
        if self.cleaned_data.get("username"):
            self.cleaned_data["username"] = self.cleaned_data["username"].strip().lower()
        return super().clean()


class ProfileForm(forms.ModelForm):
    locality = forms.ModelChoiceField(
        queryset=Locality.objects.filter(is_active=True).select_related("city"),
        required=False,
        empty_label="Select your sector / locality",
    )

    class Meta:
        model = CustomUser
        fields = ("first_name", "last_name", "phone", "locality")
        widgets = {
            "phone": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "10-digit mobile"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_fields(self)


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style_fields(self)
