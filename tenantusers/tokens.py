"""Tenant-bound JWTs: every tenant token names the schema it was issued in."""
from django.db import connection
from rest_framework_simplejwt.tokens import RefreshToken

TENANT_CLAIM = "tenant_schema"


def tenant_refresh_token(user, schema_name=None):
    """Return a refresh token for a tenant user, bound to the given (or current) schema."""
    refresh = RefreshToken.for_user(user)
    refresh[TENANT_CLAIM] = schema_name or connection.schema_name
    return refresh


def token_matches_current_schema(token):
    """True when the token was issued in the schema the request is using now."""
    claim = token.get(TENANT_CLAIM)
    return bool(claim) and claim == connection.schema_name
