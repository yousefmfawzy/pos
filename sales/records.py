from collections.abc import Mapping
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import ProtectedError
from rest_framework import serializers, status
from rest_framework.response import Response

PROTECTED_RECORD_ERROR = "This record is used by other records and cannot be deleted."
ITEMS_READ_ONLY_ERROR = "Lines cannot be changed after saving."
INVOICE_TOO_LARGE_ERROR = "The invoice total is too large."


def invoice_totals(items, tax):
    """Return (subtotal, total) for an invoice, rounded to 2 places half up."""
    subtotal = sum((item.quantity * item.unit_price for item in items), Decimal("0"))
    tax_rate = tax or Decimal("0")
    total = (subtotal + (subtotal * (tax_rate / Decimal("100")))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return subtotal, total


def check_and_set_invoice_totals(invoice, max_amount):
    """Validate and save subtotal and total for an invoice."""
    subtotal, total = invoice_totals(invoice.items.all(), invoice.tax)
    if subtotal > max_amount or total > max_amount:
        raise serializers.ValidationError({"items": [INVOICE_TOO_LARGE_ERROR]})
    invoice.subtotal = subtotal
    invoice.total = total
    invoice.save(update_fields=["subtotal", "total"])


class KeepRecordsMixin:
    """Return 409 instead of deleting or breaking records referenced by history."""

    def destroy(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": PROTECTED_RECORD_ERROR},
                status=status.HTTP_409_CONFLICT,
            )


class NoItemsOnUpdateMixin:
    """Keep lines fixed after a purchase order or invoice is saved."""

    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None and "items" in fields:
            fields["items"].required = False
        return fields

    def run_validation(self, data=serializers.empty):
        if (
            self.instance is not None
            and isinstance(data, Mapping)
            and "items" in data
        ):
            raise serializers.ValidationError({"items": [ITEMS_READ_ONLY_ERROR]})
        return super().run_validation(data)
