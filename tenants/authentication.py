"""
Authentication for tenant endpoints when accessed from public schema (e.g. base domain).
Resolves tenant from URL (pk or subdomain), switches to tenant schema, then authenticates
with tenant JWT so any tenant user can access their tenant's details.
"""
from django.db import connection
from django_tenants.utils import schema_context, get_public_schema_name
from rest_framework_simplejwt.exceptions import InvalidToken

from .models import Tenant, Domain
from tenantusers.authentication import TenantJWTAuthentication


class TenantAwareJWTAuthentication(TenantJWTAuthentication):
    """
    Authenticates tenant users when accessing tenant endpoints from public schema.
    When request.tenant is not set (e.g. base domain), extracts tenant from URL
    (pk or subdomain), switches to tenant schema, then authenticates with tenant JWT.
    """

    def authenticate(self, request):
        tenant = getattr(request, "tenant", None)

        if tenant:
            # Already in tenant context (e.g. ymy.posback.shop) - use standard flow
            return super().authenticate(request)

        # Public schema - get tenant from URL
        kwargs = getattr(request.resolver_match, "kwargs", {}) or {}
        pk = kwargs.get("pk")
        subdomain = kwargs.get("subdomain")

        if not pk and not subdomain:
            return None

        with schema_context(get_public_schema_name()):
            try:
                if pk:
                    tenant = Tenant.objects.get(pk=pk)
                elif subdomain and "." in subdomain:
                    # Full domain (e.g. ymy.posback.shop) - lookup via Domain
                    domain_obj = Domain.objects.get(domain=subdomain)
                    tenant = domain_obj.tenant
                else:
                    tenant = Tenant.objects.get(subdomain=subdomain)
            except (Tenant.DoesNotExist, ValueError, Domain.DoesNotExist):
                return None

        # Switch to tenant schema for user lookup
        connection.set_tenant(tenant)
        request.tenant = tenant

        try:
            return super().authenticate(request)
        except InvalidToken:
            return None
        finally:
            # Restore public schema for view (Tenant is in public)
            connection.set_schema_to_public()
