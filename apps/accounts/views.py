from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .context_processors import active_view
from .forms import EmailLoginForm, ProfileForm, RegistrationForm, StyledPasswordChangeForm
from .models import Notification, Role
from .notifications import notify


def _ensure_worker_profile(user) -> None:
    from apps.workers.models import WorkerProfile

    WorkerProfile.objects.get_or_create(
        user=user,
        defaults={
            "display_name": user.get_full_name() or user.first_name or "Worker",
            "phone_number": user.phone or "",
        },
    )


def register(request):
    """Register a new Sahayvo account with Customer or Service Provider role."""
    if request.user.is_authenticated:
        if request.GET.get("role") == Role.WORKER and not request.user.has_role(Role.WORKER):
            messages.info(request, "You already have a Sahayvo account — add the Service Provider role below.")
            return redirect("accounts:profile")
        return redirect("accounts:home")

    initial_role = (
        request.GET.get("role")
        if request.GET.get("role") in (Role.CUSTOMER, Role.WORKER)
        else Role.CUSTOMER
    )
    form = RegistrationForm(request.POST or None, initial={"role": initial_role})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            role = form.cleaned_data["role"]
            user.add_role(role)
            if role == Role.WORKER:
                _ensure_worker_profile(user)
            notify(
                user,
                "Welcome to Sahayvo! Your account is ready.",
                link=str(reverse_lazy("workers:dashboard" if role == Role.WORKER else "accounts:profile")),
            )
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["active_view"] = role
        if role == Role.WORKER:
            messages.success(
                request,
                "Welcome to Sahayvo! Set up your services and Greater Noida sectors to go live.",
            )
            return redirect("workers:edit_profile")
        messages.success(request, f"Welcome to Sahayvo, {user.first_name}!")
        return redirect("dashboard:customer")

    return render(request, "accounts/register.html", {"form": form})


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailLoginForm
    redirect_authenticated_user = True


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        messages.success(self.request, "Your password has been updated.")
        return super().form_valid(form)


@login_required
def home(request):
    """Route logged-in users to their currently active role dashboard."""
    view = active_view(request)
    if view == Role.ADMIN:
        return redirect("dashboard:admin")
    if view == Role.WORKER:
        return redirect("dashboard:worker")
    return redirect("dashboard:customer")


@login_required
def profile(request):
    """Manage personal details, active roles, and security links."""
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile details have been saved.")
        return redirect("accounts:profile")
    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "has_customer": request.user.has_role(Role.CUSTOMER),
            "has_worker": request.user.has_role(Role.WORKER),
        },
    )


@login_required
@require_POST
def add_role(request, role: str):
    """Add Customer or Worker role to the existing user account without duplicating accounts."""
    if role not in (Role.CUSTOMER, Role.WORKER):
        raise Http404
    already_held = request.user.has_role(role)
    request.user.add_role(role)
    request.session["active_view"] = role
    if not already_held:
        label = "service provider" if role == Role.WORKER else "customer"
        notify(
            request.user,
            f"You added the {label} role to your Sahayvo account.",
            link=str(reverse_lazy("accounts:home")),
        )
    if role == Role.WORKER:
        _ensure_worker_profile(request.user)
        messages.success(
            request,
            "You are now also a worker on the same Sahayvo account. Pick your trades and sectors below.",
        )
        return redirect("workers:edit_profile")
    messages.success(
        request,
        "You can now search and book services as a customer with the same account.",
    )
    return redirect("dashboard:customer")


@login_required
@require_POST
def switch_view(request, role: str):
    """Switch active dashboard view for users holding the requested role."""
    if not request.user.has_role(role):
        raise Http404
    request.session["active_view"] = role
    return redirect("accounts:home")


@login_required
def notifications(request):
    """Paginated list of in-app notifications for the current user."""
    qs = request.user.notifications.all()
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "accounts/notifications.html", {"page": page})


@login_required
@require_POST
def notifications_mark_all(request):
    """Mark all unread notifications as read."""
    request.user.notifications.filter(is_read=False).update(is_read=True)
    if request.headers.get("HX-Request") == "true":
        page = Paginator(request.user.notifications.all(), 20).get_page(request.GET.get("page"))
        return render(
            request,
            "accounts/partials/notifications_list.html",
            {"page": page, "unread_count": 0, "oob_badge": True},
        )
    messages.success(request, "All notifications marked as read.")
    return redirect("accounts:notifications")


@login_required
@require_POST
def notification_mark_read(request, pk: int):
    """Mark a single notification as read (supports HTMX inline update + standard redirect)."""
    note = get_object_or_404(Notification, pk=pk, user=request.user)
    if not note.is_read:
        note.is_read = True
        note.save(update_fields=["is_read"])
    if request.headers.get("HX-Request") == "true":
        unread_count = request.user.notifications.filter(is_read=False).count()
        return render(
            request,
            "accounts/partials/notification_item.html",
            {"n": note, "unread_count": unread_count, "oob_badge": True},
        )
    return redirect("accounts:notifications")


@login_required
def notification_open(request, pk: int):
    """Mark notification as read and safely redirect to its target link."""
    note = get_object_or_404(Notification, pk=pk, user=request.user)
    if not note.is_read:
        note.is_read = True
        note.save(update_fields=["is_read"])
    target = note.link or str(reverse_lazy("accounts:notifications"))
    if not url_has_allowed_host_and_scheme(str(target), allowed_hosts={request.get_host()}):
        target = str(reverse_lazy("accounts:notifications"))
    return redirect(target)
