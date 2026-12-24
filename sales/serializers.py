from decimal import Decimal

from django.db import transaction
from rest_framework import serializers
from .models import (
    Product,
    Voucher, 
    Supplier,
    OrderItem,
    Order,
    Returns_of_supplier,
    Receipt,
    PurchaseOrderItem,
    PurchaseOrder,
    Invoice,
    InvoiceItem,
    SupplierReturn,
    CustomerReturn,
    PaymentMethod
)
from tenants.models import MeasureUnit
from manager.models import TenantCategory, TenantSubcategory
from .records import NoItemsOnUpdateMixin, check_and_set_invoice_totals
from .returns import ReasonOnlyOnUpdateMixin, pick_return_line



class MeasureUnitSerializer(serializers.ModelSerializer):
    """Serializer for unit type details"""
    code = serializers.CharField(source='abbreviation', read_only=True)
    
    class Meta:
        model = MeasureUnit
        fields = ['id', 'name', 'code']


class SupplierDetailSerializer(serializers.ModelSerializer):
    """Serializer for supplier details"""
    class Meta:
        model = Supplier
        fields = ['id', 'supplier_name']


# Foreign keys that ProductSerializer reads for every product.
PRODUCT_RELATIONS = ("category", "subcategory", "unit_type", "Supplier")


def apply_stock_status(values, current_stock, min_stock):
    """Set status and suspended from stock levels."""
    if current_stock is not None and min_stock is not None:
        if current_stock < min_stock:
            values['status'] = 'Low Stock'
        else:
            values['status'] = 'In Stock'
        if current_stock <= 0:
            values['suspended'] = True


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    subcategory = serializers.SerializerMethodField()  
    unit_type = MeasureUnitSerializer(read_only=True)
    supplier_detail = SupplierDetailSerializer(source='Supplier',read_only=True)
    

    
    # Write fields for POST/PATCH (accept IDs)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=TenantCategory.objects.all(),  
        source='category',
        write_only=True,
        required=False,
        allow_null=True
    )
    subcategory_id = serializers.PrimaryKeyRelatedField(
        queryset=TenantSubcategory.objects.all(),  # Will be set in __init__
        source='subcategory',
        write_only=True,
        required=False,
        allow_null=True
    )
    unit_type_id = serializers.PrimaryKeyRelatedField(
        queryset=MeasureUnit.objects.all(),  
        source='unit_type',
        write_only=True,
        required=False,
        allow_null=True
    )
    supplier_id = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all(),  
        source='Supplier',
        write_only=True,
        required=False,
        allow_null=True
    )
    class Meta: 
        model = Product
        fields = [
            'id',
            'arabic_name',
            'english_name',
            'description',
            'category',      # Read field
            'subcategory',  # Read field - right after category
            'price',
            'image',
            'product_no',
            'barcode',
            'current_stock',
            'min_stock',
            'unit_size',
            'unit_type',
            'status',
            'supplier_detail',
            'suspended',
            # Write-only fields (won't appear in response)
            'category_id',
            'subcategory_id',
            'unit_type_id',
            'supplier_id',
        ]    

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        

    def validate_category_id(self, value):
        """Validate that category is active before allowing product assignment"""
        if value is not None:
            if not value.is_active:
                raise serializers.ValidationError(
                    "Cannot assign product to an inactive category. Please select an active category."
                )
        return value



    def validate_subcategory_id(self, value):
        """Validate that subcategory is active and belongs to the product's category"""
        if value is not None:
            if not value.is_active:
                raise serializers.ValidationError(
                    "Cannot assign product to an inactive subcategory. Please select an active subcategory."
                )
            # Get the category from the instance or from the data being validated
            category = getattr(self.instance, 'category', None) if self.instance else None
            # If category is being set in the same request, get it from initial_data
            if not category and hasattr(self, 'initial_data'):
                category_id = self.initial_data.get('category_id') or self.initial_data.get('category')
                if category_id:
                    if isinstance(category_id, dict):
                        category_id = category_id.get('id')
                    try:
                        category = TenantCategory.objects.get(id=category_id)
                    except (TenantCategory.DoesNotExist, TypeError, ValueError):
                        pass
            
            # Validate that subcategory belongs to the product's category
            if category and value.category != category:
                raise serializers.ValidationError(
                    f"Subcategory '{value.name}' belongs to category '{value.category.name}', "
                    f"but the product is assigned to category '{category.name}'. "
                    "Subcategory must belong to the same category as the product."
                )
            return value

    def get_category(self, obj):
        """Return category as object with name"""
        if obj.category:
            return {
                "id": obj.category.id,
                "name": obj.category.name
            }
        return None
    
    def get_subcategory(self, obj):
        """Return subcategory as object with name"""
        if obj.subcategory:
             return {
                "id": obj.subcategory.id,
                "name": obj.subcategory.name
            }
        return None
     
    def validate(self, attrs):
        # Get the category being set (from attrs or existing instance)
        new_category = attrs.get('category')
        existing_category = self.instance.category if self.instance else None
        category_changed = new_category and new_category != existing_category
        
        # Get the subcategory being set (from attrs or existing instance)
        new_subcategory = attrs.get('subcategory')
        existing_subcategory = self.instance.subcategory if self.instance else None
        
        # If category is being changed and subcategory is not explicitly provided
        if category_changed and 'subcategory' not in attrs:
            # If there's an existing subcategory that doesn't belong to the new category, remove it
            if existing_subcategory and existing_subcategory.category != new_category:
                attrs['subcategory'] = None  # Automatically remove subcategory
        
        # If both category and subcategory are provided, validate they match
        if new_subcategory and new_category:
            if new_subcategory.category != new_category:
                raise serializers.ValidationError({
                    'subcategory_id': (
                        f"Subcategory '{new_subcategory.name}' belongs to category '{new_subcategory.category.name}', "
                        f"but the product is assigned to category '{new_category.name}'. "
                        "Subcategory must belong to the same category as the product."
                    )
                })
        
        # If subcategory is provided but category is not (using existing category)
        if new_subcategory and not new_category and existing_category:
            if new_subcategory.category != existing_category:
                raise serializers.ValidationError({
                    'subcategory_id': (
                        f"Subcategory '{new_subcategory.name}' belongs to category '{new_subcategory.category.name}', "
                        f"but the product is assigned to category '{existing_category.name}'. "
                        "Subcategory must belong to the same category as the product."
                    )
                })
        
        # Stock validation on creation; updates apply it against the locked row.
        if self.instance is None:
            apply_stock_status(attrs, attrs.get('current_stock'), attrs.get('min_stock'))

        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = Product.objects.select_for_update().get(pk=instance.pk)
        current_stock = validated_data.get('current_stock', instance.current_stock)
        min_stock = validated_data.get('min_stock', instance.min_stock)
        apply_stock_status(validated_data, current_stock, min_stock)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if validated_data:
            instance.save(update_fields=list(validated_data))
        return instance
     


    def to_internal_value(self, data):
        """Handle incoming data - allow ID input for foreign keys"""
        # Handle category
        if 'category' in data:
            category_value = data.get('category')
            if isinstance(category_value, dict):
                data['category_id'] = category_value.get('id')
            elif category_value is not None:
                data['category_id'] = category_value
            if 'category_id' not in data:
                data.pop('category', None)
        
        # Handle subcategory
        if 'subcategory' in data:
            subcategory_value = data.get('subcategory')
            if isinstance(subcategory_value, dict):
                data['subcategory_id'] = subcategory_value.get('id')
            elif subcategory_value is not None:
                data['subcategory_id'] = subcategory_value
            if 'subcategory_id' not in data:
                data.pop('subcategory', None)
        
        # Handle unit_type
        if 'unit_type' in data:
            unit_type_value = data.get('unit_type')
            if isinstance(unit_type_value, dict):
                data['unit_type_id'] = unit_type_value.get('id')
            elif unit_type_value is not None:
                data['unit_type_id'] = unit_type_value
            if 'unit_type_id' not in data:
                data.pop('unit_type', None)
        
        # Handle Supplier (accept both 'Supplier' and 'supplier_detail' for backward compatibility)
        if 'Supplier' in data:
            supplier_value = data.get('Supplier')
            if isinstance(supplier_value, dict):
                data['supplier_id'] = supplier_value.get('id')
            elif supplier_value is not None:
                data['supplier_id'] = supplier_value
            if 'supplier_id' not in data:
                data.pop('Supplier', None)
        
        if 'supplier_detail' in data:
            supplier_value = data.get('supplier_detail')
            if isinstance(supplier_value, dict):
                data['supplier_id'] = supplier_value.get('id')
            elif supplier_value is not None:
                data['supplier_id'] = supplier_value
            if 'supplier_id' not in data:
                data.pop('supplier_detail', None)
            
        return super().to_internal_value(data)


class OrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(), source="product"
    )

    class Meta:
        model = OrderItem
        fields = ["id", "product_id", "quantity", "unit_price"]
        read_only_fields = ["unit_price"]
        extra_kwargs = {"quantity": {"required": True, "min_value": 1}}

    def validate(self, attrs):
        # A PATCH of the order skips the required check of its lines too, but it replaces them.
        missing = {
            name: ["This field is required."]
            for name, source in (("product_id", "product"), ("quantity", "quantity"))
            if source not in attrs
        }
        if missing:
            raise serializers.ValidationError(missing)
        return attrs


def lock_products(product_ids):
    """Lock the product rows and return them by id with their current stock.

    The fixed order keeps parallel orders for the same products from deadlocking.
    """
    rows = Product.objects.select_for_update().filter(pk__in=product_ids).order_by("pk")
    return {product.pk: product for product in rows}


# The largest amount that fits Order.subtotal and Order.total_amount.
MAX_ORDER_AMOUNT = Decimal("99999999.99")


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = ["id", "customer", "seller", "status", "payment_type", "date", "items","total_amount","subtotal","delivery_option","discount"]
        # The server calculates the totals. A client cannot choose what an order costs.
        read_only_fields = ["id", "date", "total_amount", "subtotal"]
        extra_kwargs = {"discount": {"min_value": 0}}

    def validate_status(self, value):
        if self.instance is None and Order.is_cancelled_status(value):
            raise serializers.ValidationError("A new order cannot be created as cancelled.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items")
        products = lock_products({item["product"].pk for item in items_data})
        order = Order.objects.create(**validated_data)
        self._add_items(order, items_data, products, sold_at={})
        self._set_totals(order)
        return order

    @transaction.atomic
    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        # Two edits of one order must not both return its old items to stock. The locked row is
        # used from here on, because a return may have changed the totals since it was loaded.
        instance = Order.objects.select_for_update().get(pk=instance.pk)

        if instance.is_cancelled:
            raise serializers.ValidationError(
                {"status": ["A cancelled order cannot be changed."]}
            )

        new_status = validated_data.get("status")
        if new_status is not None and Order.is_cancelled_status(new_status):
            if items_data is not None or set(validated_data) != {"status"}:
                raise serializers.ValidationError(
                    {"status": ["Cancel the order without other changes."]}
                )
            old_items = list(instance.items.all())
            products = lock_products({item.product_id for item in old_items})
            for old_item in old_items:
                product = products[old_item.product_id]
                product.current_stock += old_item.quantity
                product.save(update_fields=["current_stock"])
            instance.status = Order.CANCELLED_STATUS
            instance.save()
            return instance

        # Update order main fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update items if provided
        if items_data is not None:
            old_items = list(instance.items.all())
            products = lock_products(
                {item.product_id for item in old_items}
                | {item["product"].pk for item in items_data}
            )
            for old_item in old_items:
                product = products[old_item.product_id]
                product.current_stock += old_item.quantity
                product.save(update_fields=["current_stock"])

            instance.items.all().delete()
            # A product that was already on the order keeps the price it was sold at.
            sold_at = {item.product_id: item.unit_price for item in old_items}
            self._add_items(instance, items_data, products, sold_at)

        # Other edits, such as a new status, leave the totals of an old order as they are.
        if items_data is not None or "discount" in validated_data:
            self._set_totals(instance)

        return instance

    def _set_totals(self, order):
        subtotal = order.items_subtotal()
        if subtotal > MAX_ORDER_AMOUNT:
            raise serializers.ValidationError({"items": "The order total is too large."})
        if (order.discount or 0) > subtotal:
            raise serializers.ValidationError(
                {"discount": "The discount is larger than the order."}
            )
        order.recalculate_totals()

    def _add_items(self, order, items_data, products, sold_at):
        """Take every line from the locked products, so repeated lines add up."""
        for item in items_data:
            product = products[item["product"].pk]
            if product.current_stock < item["quantity"]:
                raise serializers.ValidationError(
                    {"detail": f"Not enough stock for {product.english_name}"}
                )
            product.current_stock -= item["quantity"]
            product.save(update_fields=["current_stock"])
            OrderItem.objects.create(
                order=order, unit_price=sold_at.get(product.pk, product.price), **item
            )


class ReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Receipt
        fields = "__all__" 

class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = "__all__"


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOrderItem
        fields = ['id', 'item_name', 'quantity', 'unit_price', 'subtotal']
        read_only_fields = ['subtotal']
        extra_kwargs = {
            'quantity': {'required': True, 'min_value': 1},
            'unit_price': {'min_value': 0},
        }


class PurchaseOrderSerializer(NoItemsOnUpdateMixin, serializers.ModelSerializer):
    items = PurchaseOrderItemSerializer(many=True)

    class Meta:
        model = PurchaseOrder
        fields = ['id', 'supplier', 'expected_delivery', 'status', 'notes', 'items']

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        purchase_order = PurchaseOrder.objects.create(**validated_data)

        for item in items_data:
            PurchaseOrderItem.objects.create(
                purchase_order=purchase_order,
                item_name=item['item_name'],
                quantity=item['quantity'],
                unit_price=item['unit_price'],
                subtotal=item['quantity'] * item['unit_price']
            )
        return purchase_order
    

class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ['id', 'item_name', 'quantity', 'unit_price', 'subtotal']
        extra_kwargs = {
            'quantity': {'required': True, 'min_value': 1},
            'unit_price': {'min_value': 0},
        }

    subtotal = serializers.SerializerMethodField()

    def get_subtotal(self, obj):
        return obj.subtotal()


class InvoiceSerializer(NoItemsOnUpdateMixin, serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)

    class Meta:
        model = Invoice
        fields = [
            'id', 'supplier',  'issue_date', 'due_date',
            'status', 'payment_method', 'notes',
            'subtotal', 'tax', 'total',
            'items'
        ]
        read_only_fields = ['subtotal', 'total']
        extra_kwargs = {'tax': {'min_value': 0}}

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        invoice = Invoice.objects.create(**validated_data)

        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)

        check_and_set_invoice_totals(invoice, MAX_ORDER_AMOUNT)
        return invoice

    @transaction.atomic
    def update(self, instance, validated_data):
        validated_data.pop('items', None)
        instance = Invoice.objects.select_for_update().get(pk=instance.pk)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if 'tax' in validated_data:
            check_and_set_invoice_totals(instance, MAX_ORDER_AMOUNT)
        return instance
    

class ReturnSerializer(ReasonOnlyOnUpdateMixin, serializers.ModelSerializer):
    reason_field = "return_reason"

    class Meta:
        model = Returns_of_supplier
        fields = ["id","supplier" ,"purchase_item", "quantity", "return_reason", "created_at"]
        extra_kwargs = {"quantity": {"min_value": 1}}

    @transaction.atomic
    def create(self, validated_data):
        # Checked on the locked row, so two returns at once cannot take the same items.
        purchase_item = PurchaseOrderItem.objects.select_for_update().get(
            pk=validated_data["purchase_item"].pk
        )
        # A purchase order can have no supplier, for example after the supplier was deleted.
        ordered_from = purchase_item.purchase_order.supplier_id
        if ordered_from is not None and ordered_from != validated_data["supplier"].pk:
            raise serializers.ValidationError(
                {"supplier": "This item was not bought from this supplier."}
            )
        if validated_data["quantity"] > purchase_item.quantity:
            raise serializers.ValidationError(
                {"quantity": "Return quantity exceeds purchased quantity."}
            )

        # Keep the item at zero: deleting it would cascade to its return records.
        purchase_item.quantity -= validated_data["quantity"]
        purchase_item.save()
        validated_data["purchase_item"] = purchase_item
        return super().create(validated_data)
    
class VoucherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Voucher
        fields = "__all__"

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Ensure this value is greater than 0.")
        return value

    def validate(self, data):
        def value(field):
            if field in data:
                return data[field]
            return getattr(self.instance, field, None)

        v_type = value("voucher_type")

        # A voucher that changes its type does not keep the details of the old type.
        if self.instance is not None and v_type != self.instance.voucher_type:
            if v_type == "Supplier":
                data.update(category=None, recipient=None)
            else:
                data["supplier"] = None

        if v_type == "Supplier" and not value("supplier"):
            raise serializers.ValidationError("Supplier is required for Supplier Payment Voucher.")
        
        if v_type == "Expense" and (not value("category") or not value("recipient")):
            raise serializers.ValidationError("Category and Recipient are required for Expense Voucher.")

        return data
    
class SupplierReturnSerializer(ReasonOnlyOnUpdateMixin, serializers.ModelSerializer):
    reason_field = "reason"

    class Meta:
        model = SupplierReturn
        fields = ['order', 'product', 'quantity', 'reason']

    def validate(self, data):
        if self.context.get("skip_item_validation"):
            return data

        order = data['order']  # PurchaseOrder instance
        product_item = data['product']  # PurchaseOrderItem instance
        quantity = data['quantity']

        # Check that the product belongs to this order
        purchase_items = PurchaseOrderItem.objects.filter(
            id=product_item.id,
            purchase_order=order
        )

        if not purchase_items.exists():
            raise serializers.ValidationError({
                'product': 'This product does not belong to the specified order.'
            })

        purchase_order_item = purchase_items.first()

        # Check return quantity
        if quantity > purchase_order_item.quantity:
            raise serializers.ValidationError({
                'quantity': 'Return quantity exceeds ordered quantity.'
            })

        return data



class CustomerReturnSerializer(ReasonOnlyOnUpdateMixin, serializers.ModelSerializer):
    reason_field = "reason"

    class Meta:
        model = CustomerReturn
        fields = ['order', 'product', 'quantity', 'reason']
        extra_kwargs = {"quantity": {"min_value": 1}}

    def validate(self, data):
        if self.context.get("skip_item_validation"):
            return data

        order = data["order"]
        product = data["product"]
        quantity = data["quantity"]

        # check if order item exists
        order_item = pick_return_line(
            OrderItem.objects.filter(order=order, product=product), quantity
        )
        if order_item is None:
            raise serializers.ValidationError(
                {"product": "This product does not belong to the specified order."}
            )

        # check if return quantity valid
        if quantity > order_item.quantity:
            raise serializers.ValidationError(
                {"quantity": "Return quantity exceeds ordered quantity."}
            )

        return data




class PaymentMethodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentMethod
        fields = [
            'id', 'name', 'code', 'description', 'is_active',
            'display_order', 'requires_confirmation', 'icon',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

    def validate_code(self, value):
        """Ensure code is unique within tenant scope (handled at DB level with unique=True)"""
        # Convert to lowercase for consistency
        return value.lower().strip()
    
    def validate(self, attrs):
        """Additional validation"""
        # Ensure display_order is not negative
        display_order = attrs.get('display_order', self.instance.display_order if self.instance else 0)
        if display_order < 0:
            raise serializers.ValidationError({
                'display_order': 'Display order cannot be negative.'
            })
        return attrs


