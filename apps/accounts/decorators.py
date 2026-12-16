"""Role-based access control decorators and mixins used by protected Sahayvo views."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .models import Role


def role_required(*roles: str):
    """Allow access only to authenticated users holding at least one of the given roles."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not request.user.has_any_role(*roles):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


customer_required = role_required(Role.CUSTOMER)
worker_required = role_required(Role.WORKER)


def admin_required(view):
    """Allow access only to platform staff administrators."""

    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


class RoleRequiredMixin(LoginRequiredMixin):
    """Class-based view mixin enforcing one or more Sahayvo user roles."""

    required_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.required_roles and not request.user.has_any_role(*self.required_roles):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class CustomerRequiredMixin(RoleRequiredMixin):
    required_roles = (Role.CUSTOMER,)


class WorkerRequiredMixin(RoleRequiredMixin):
    required_roles = (Role.WORKER,)


class AdminRequiredMixin(LoginRequiredMixin):
    """Class-based view mixin enforcing staff administrator access."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_staff:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
