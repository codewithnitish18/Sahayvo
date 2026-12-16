from django.conf import settings

from .models import Role


def active_view(request) -> str:
    """Determine which role dashboard a multi-role user is currently viewing."""
    user = request.user
    chosen = request.session.get("active_view")
    if chosen and user.has_role(chosen):
        return chosen
    if user.is_staff:
        return Role.ADMIN
    if user.has_role(Role.WORKER) and not user.has_role(Role.CUSTOMER):
        return Role.WORKER
    return Role.CUSTOMER


def sahayvo(request) -> dict:
    """Shared template context for Sahayvo navigation, notifications, and active role."""
    ctx = {
        "SITE_NAME": "Sahayvo",
        "SAHAYVO": settings.SAHAYVO,
    }
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        ctx["unread_count"] = user.notifications.filter(is_read=False).count()
        ctx["recent_notifications"] = list(user.notifications.all()[:5])
        ctx["active_view"] = active_view(request)
        ctx["dual_role"] = user.has_role(Role.CUSTOMER) and user.has_role(Role.WORKER)
    return ctx
