"""In-app notification helpers shared across Sahayvo apps."""
from django.contrib.auth import get_user_model

from .models import Notification


def notify(user, message: str, link: str = "") -> Notification | None:
    """Create an unread notification for a single user."""
    if user is None:
        return None
    return Notification.objects.create(
        user=user,
        message=message[:255],
        link=link[:200],
    )


def notify_admins(message: str, link: str = "") -> list[Notification]:
    """Send an unread notification to all active staff administrators."""
    User = get_user_model()
    return [
        Notification.objects.create(user=admin, message=message[:255], link=link[:200])
        for admin in User.objects.filter(is_staff=True, is_active=True)
    ]
