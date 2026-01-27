from rest_framework.permissions import BasePermission
from custom_auth.models import SaasUser

class IsSaaSAdmin(BasePermission):
    """
    Permission class to check if user is a SaaS admin (has is_admin=True).
    """
    def has_permission(self, request, view):
        # Check if user is authenticated and is a SaaS admin
        return (
            request.user and
            request.user.is_authenticated and
            isinstance(request.user, SaasUser) and
            request.user.is_admin == True
        )