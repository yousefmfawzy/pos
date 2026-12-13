"""JWT authentication for the SaaS admin API in the public schema."""
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from tenantusers.tokens import TENANT_CLAIM


class SaasJWTAuthentication(JWTAuthentication):
    """Rejects tenant tokens, so a tenant user's token never authenticates a SaaS user."""

    def get_user(self, validated_token):
        if validated_token.get(TENANT_CLAIM):
            raise InvalidToken("Tenant tokens are not valid for the SaaS API")
        return super().get_user(validated_token)
