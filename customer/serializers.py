from django.db import transaction
from rest_framework import serializers
from .models import Customer,Invoice,InvoiceItem,Returns_of_customer
from sales.returns import (
    ReasonOnlyOnUpdateMixin,
    ReturnRefused,
    pick_return_line,
    take_customer_return,
)
from sales.records import (
    NoItemsOnUpdateMixin,
    check_and_set_invoice_totals,
    invoice_totals,
)
from sales.serializers import MAX_ORDER_AMOUNT, ProductSerializer
from sales.models import Product
from sales.models import Order, OrderItem

PRICES_UNKNOWN_ERROR = (
    "The lines of this invoice do not add up to its subtotal, so its tax cannot be changed."
)


class customerSerializers (serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = "__all__"
        extra_kwargs = {
            'customer_name': {'required': False, 'allow_blank': True},
            'customer_email': {'required': False, 'allow_blank': True},
            'customer_address': {'required': False, 'allow_blank': True},
        }
        
class InvoiceItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(), source="product", write_only=True
    )

    class Meta:
        model = InvoiceItem
        fields = ["id", "product", "product_id", "quantity", "unit_price"]
        read_only_fields = ["unit_price"]
        extra_kwargs = {"quantity": {"required": True, "min_value": 1}}


class InvoiceSerializer(NoItemsOnUpdateMixin, serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)

    class Meta:
        model = Invoice
        fields = ["id", "customer_name","customer_phone" ,"issue_date","due_date", "items","subtotal", "tax", "total", "notes", "payment_method", "status"]
        read_only_fields = ["subtotal", "total"]
        extra_kwargs = {"tax": {"min_value": 0}}

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items")
        invoice = Invoice.objects.create(**validated_data)
        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)
        check_and_set_invoice_totals(invoice, MAX_ORDER_AMOUNT)
        return invoice

    @transaction.atomic
    def update(self, instance, validated_data):
        validated_data.pop("items", None)
        instance = Invoice.objects.select_for_update().get(pk=instance.pk)
        tax_changed = (
            "tax" in validated_data and (validated_data["tax"] or 0) != (instance.tax or 0)
        )
        if tax_changed:
            # Lines from before migration 0008 hold a later product price. Recalculating such an
            # invoice would change what the customer was charged.
            subtotal, _ = invoice_totals(instance.items.all(), instance.tax)
            if subtotal != instance.subtotal:
                raise serializers.ValidationError({"tax": [PRICES_UNKNOWN_ERROR]})
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if tax_changed:
            check_and_set_invoice_totals(instance, MAX_ORDER_AMOUNT)
        return instance
    




class ReturnSerializer(ReasonOnlyOnUpdateMixin, serializers.ModelSerializer):
    reason_field = "return_reason"
    order_id = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all(), write_only=True)
    product_id = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all(), write_only=True)
    order_id_display = serializers.SerializerMethodField(read_only=True)
    product_id_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Returns_of_customer
        fields = [
            "id", "customer",
            "order_id", "product_id",
            "order_id_display", "product_id_display",
            "quantity", "return_reason", "created_at"
        ]
        extra_kwargs = {
            "customer": {"read_only": True,"required": False},
            "quantity": {"min_value": 1},
        }

    def get_order_id_display(self, obj):
        if obj.order_id is not None:
            return obj.order_id
        if obj.order_item:
            return obj.order_item.order_id
        return None

    def get_product_id_display(self, obj):
        if obj.product_id is not None:
            return obj.product_id
        if obj.order_item:
            return obj.order_item.product_id
        return None

    def validate(self, data):
        # Only validate order/product/quantity when creating or when those fields are sent (not on PATCH with e.g. return_reason only)
        if "order_id" not in data or "product_id" not in data:
            return data

        order = data["order_id"]
        product = data["product_id"]
        quantity = data.get("quantity")
        if quantity is None:
            return data

        order_item = pick_return_line(
            OrderItem.objects.filter(order=order, product=product), quantity
        )
        if order_item is None:
            raise serializers.ValidationError(
                "No order line found for this order and product."
            )

        if order_item.is_returned:
            raise serializers.ValidationError("This item cannot be returned.")

        if quantity > order_item.quantity:
            raise serializers.ValidationError(
                f"Return quantity cannot exceed order quantity ({order_item.quantity})."
            )

        data["order_item"] = order_item
        data["customer"] = order.customer  # Can be None now
        return data

    def create(self, validated_data):
        order = validated_data.pop("order_id")
        product = validated_data.pop("product_id")
        validated_data.pop("order_item", None)
        validated_data.pop("customer", None)
        qty_to_return = validated_data["quantity"]

        with transaction.atomic():
            try:
                result = take_customer_return(order.pk, product.pk, qty_to_return)
            except ReturnRefused as exc:
                raise serializers.ValidationError(str(exc))

            validated_data["order"] = result.order
            validated_data["product"] = result.product
            validated_data["customer"] = result.order.customer
            validated_data["order_item"] = result.order_item
            return Returns_of_customer.objects.create(**validated_data)


