from collections.abc import Mapping
from dataclasses import dataclass
from typing import Optional

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import F
from rest_framework import serializers

from .models import Order, OrderItem, Product

REASON_ONLY_ERROR = "A posted return cannot be changed. Only its reason can be edited."


class ReturnRefused(Exception):
    """Raised when a return cannot be applied to the order."""


@dataclass(frozen=True)
class CustomerReturnResult:
    order: Order
    product: Product
    order_item: Optional[OrderItem]
    quantity_left: int


def pick_return_line(lines, quantity):
    """Choose the order line a return is taken from, or None if there are no lines.

    A product can be on several lines of one order. Lines already marked as returned come last,
    then the oldest line that covers the quantity wins. If no line covers it, the largest one is
    returned so that the caller's quantity check refuses the return.
    """
    return min(
        lines,
        key=lambda line: (bool(line.is_returned), -min(line.quantity, quantity), line.pk),
        default=None,
    )


def take_customer_return(order_id, product_id, quantity):
    """Apply a customer return to the order line and product stock."""
    with transaction.atomic():
        # Lock order, lines, then product in a fixed order so parallel returns cannot clash.
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.is_cancelled:
            raise ReturnRefused("This order is cancelled.")
        order_item = pick_return_line(
            OrderItem.objects.select_for_update()
            .filter(order=order, product_id=product_id)
            .order_by("pk"),
            quantity,
        )
        if order_item is None:
            raise ReturnRefused("Product not found in this order.")
        if order_item.is_returned:
            raise ReturnRefused("This item cannot be returned.")
        if quantity > order_item.quantity:
            raise ReturnRefused("Return quantity exceeds ordered quantity.")

        product = Product.objects.select_for_update().get(pk=product_id)

        order_item.quantity -= quantity
        if order_item.quantity == 0:
            order_item.delete()
            order_item = None
            quantity_left = 0
        else:
            order_item.save()
            quantity_left = order_item.quantity

        order.recalculate_totals()

        Product.objects.filter(pk=product.pk).update(
            current_stock=F("current_stock") + quantity
        )
        product.refresh_from_db()

        return CustomerReturnResult(
            order=order,
            product=product,
            order_item=order_item,
            quantity_left=quantity_left,
        )


class ReasonOnlyOnUpdateMixin:
    """Allow updating only the reason field on an already posted return."""

    reason_field = None

    def run_validation(self, data=serializers.empty):
        if self.instance is None:
            return super().run_validation(data)
        is_empty_value, data = self.validate_empty_values(data)
        if is_empty_value:
            return data
        if isinstance(data, Mapping):
            blocked = {
                name: [REASON_ONLY_ERROR]
                for name, field in self.fields.items()
                if not field.read_only and name != self.reason_field and name in data
            }
            if blocked:
                raise serializers.ValidationError(blocked)
        value = self.to_internal_value(data)
        try:
            self.run_validators(value)
        except (serializers.ValidationError, DjangoValidationError) as exc:
            raise serializers.ValidationError(detail=serializers.as_serializer_error(exc))
        return value
