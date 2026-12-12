from rest_framework.permissions import BasePermission

from .auth import ServicePrincipal, role_of


class IsStaff(BasePermission):
    """Admin or caregiver. (Patients get only the specific endpoints that opt in with IsAnyUser.)"""
    message = "You do not have permission to do that."

    def has_permission(self, request, view):
        u = request.user
        if isinstance(u, ServicePrincipal):
            return getattr(view, "allow_service", False)
        return bool(u and u.is_authenticated and role_of(u) in ("admin", "caregiver"))


class IsAnyUser(BasePermission):
    """Any signed-in person, including patients (the worker/bot key does not count)."""

    def has_permission(self, request, view):
        u = request.user
        if isinstance(u, ServicePrincipal):
            return getattr(view, "allow_service", False)
        return bool(u and u.is_authenticated and role_of(u))


class IsAdmin(BasePermission):
    message = "Only an administrator can do that."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and not isinstance(u, ServicePrincipal) and role_of(u) == "admin")
