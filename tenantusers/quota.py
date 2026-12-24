"""The number of users a tenant can still add. Every path that adds or deletes a user goes through here."""
from django.db.models import F
from rest_framework.exceptions import ValidationError

from tenants.models import Tenant


def take_user_slot(schema_name):
    """Use one slot and return the tenant. Call it in the transaction that creates the user.

    The locked row makes parallel requests wait, so two of them cannot use the last slot. If the
    user cannot be saved, the rollback gives the slot back.
    """
    tenant = Tenant.objects.select_for_update().get(schema_name=schema_name)
    if tenant.no_users <= 0:
        raise ValidationError({"error": "Number of users exceeded"})
    Tenant.objects.filter(pk=tenant.pk).update(no_users=F("no_users") - 1)
    return tenant


def free_user_slot(schema_name):
    """Give one slot back. Call it in the transaction that deletes the user."""
    Tenant.objects.filter(schema_name=schema_name).update(no_users=F("no_users") + 1)
