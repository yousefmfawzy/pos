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
from manager.models import TenantCategory
from tenants.models import MeasureUnit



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


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    unit_type = MeasureUnitSerializer(read_only=True)
    Supplier = SupplierDetailSerializer(read_only=True)
    

    
    # Write fields for POST/PATCH (accept IDs)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=None,  # Will be set in __init__
        source='category',
        write_only=True,
        required=False,
        allow_null=True
    )
    unit_type_id = serializers.PrimaryKeyRelatedField(
        queryset=None,  # Will be set in __init__
        source='unit_type',
        write_only=True,
        required=False,
        allow_null=True
    )
    supplier_id = serializers.PrimaryKeyRelatedField(
        queryset=None,  # Will be set in __init__
        source='Supplier',
        write_only=True,
        required=False,
        allow_null=True
    )
    class Meta: 
        model = Product
        fields = "__all__"
    

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set querysets for write fields
        
        self.fields['category_id'].queryset = TenantCategory.objects.all()
        self.fields['unit_type_id'].queryset = MeasureUnit.objects.all()
        self.fields['supplier_id'].queryset = Supplier.objects.all()
    

    def validate_category_id(self, value):
        """Validate that category is active before allowing product assignment"""
        if value is not None:
            if not value.is_active:
                raise serializers.ValidationError(
                    "Cannot assign product to an inactive category. Please select an active category."
                )
        return value
        
    def get_category(self, obj):
        """Return category as object with name if it's a CharField"""
        if obj.category:
            # If category is a string (CharField)
            if isinstance(obj.category, str):
                return {
                    "id": None,
                    "name": obj.category
                }
            # If category is a TenantCategory object (ForeignKey)
            else:
                return {
                    "id": obj.category.id,
                    "name": obj.category.name
                }
        return None
     
    def validate(self, attrs):
        current_stock = attrs.get('current_stock', getattr(self.instance, 'current_stock', None))
        min_stock = attrs.get('min_stock', getattr(self.instance, 'min_stock', None))

        if current_stock is not None and min_stock is not None:
            if current_stock < min_stock:
                attrs['status'] = 'Low Stock'
            else:
                attrs['status'] = 'In Stock'
            if current_stock <= 0:
                attrs['suspended'] = True

        return attrs

   

    def to_internal_value(self, data):
        """Handle incoming data - allow ID input for foreign keys"""
        # Store original data for category, unit_type, and Supplier
        category_id = data.get('category')
        unit_type_id = data.get('unit_type')
        supplier_id = data.get('Supplier')
        
        if 'category' in data:
            category_value = data.get('category')
            if isinstance(category_value, dict):
                data['category_id'] = category_value.get('id')
            elif category_value is not None:
                data['category_id'] = category_value
            # Remove 'category' to avoid conflict
            if 'category_id' not in data:
                data.pop('category', None)
        
        if 'unit_type' in data:
            unit_type_value = data.get('unit_type')
            if isinstance(unit_type_value, dict):
                data['unit_type_id'] = unit_type_value.get('id')
            elif unit_type_value is not None:
                data['unit_type_id'] = unit_type_value
            # Remove 'unit_type' to avoid conflict
            if 'unit_type_id' not in data:
                data.pop('unit_type', None)
        
        if 'Supplier' in data:
            supplier_value = data.get('Supplier')
            if isinstance(supplier_value, dict):
                data['supplier_id'] = supplier_value.get('id')
            elif supplier_value is not None:
                data['supplier_id'] = supplier_value
            # Remove 'Supplier' to avoid conflict
            if 'supplier_id' not in data:
                data.pop('Supplier', None)
            
        return super().to_internal_value(data)

# ... existing code ...



class OrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(), source="product"
    )

    class Meta:
        model = OrderItem
        fields = ["id", "product_id", "quantity"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = ["id", "customer", "seller", "status", "payment_type", "date", "items","total_amount","subtotal","delivery_option","discount"]
        read_only_fields = ["id", "date"]

    def create(self, validated_data):
        items_data = validated_data.pop("items")
        order = Order.objects.create(**validated_data)

        for item in items_data:
            product = item["product"]

            if product.current_stock < item["quantity"]:
                raise serializers.ValidationError(
                    {"detail": f"Not enough stock for {product.name}"}
                )

            product.current_stock -= item["quantity"]
            product.save()

            OrderItem.objects.create(order=order, **item)

        return order

    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)

        # Update order main fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Update items if provided
        if items_data is not None:
            for old_item in instance.items.all():
                old_item.product.current_stock += old_item.quantity
                old_item.product.save()

            instance.items.all().delete()

            for item in items_data:
                product = item["product"]
                if product.current_stock < item["quantity"]:
                    raise serializers.ValidationError(
                        {"detail": f"Not enough stock for {product.name}"}
                    )
                product.current_stock -= item["quantity"]
                product.save()
                OrderItem.objects.create(order=instance, **item)

        return instance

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


class PurchaseOrderSerializer(serializers.ModelSerializer):
    items = PurchaseOrderItemSerializer(many=True)

    class Meta:
        model = PurchaseOrder
        fields = ['id', 'supplier', 'expected_delivery', 'status', 'notes', 'items']

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        purchase_order = PurchaseOrder.objects.create(**validated_data)

        total = 0
        for item in items_data:
            subtotal = item['quantity'] * item['unit_price']
            order_item = PurchaseOrderItem.objects.create(
                purchase_order=purchase_order,
                item_name=item['item_name'],
                quantity=item['quantity'],
                unit_price=item['unit_price'],
                subtotal=subtotal
            )
            total += subtotal

        purchase_order.total_amount = total
        purchase_order.save()
        return purchase_order
    

class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ['id', 'item_name', 'quantity', 'unit_price', 'subtotal']

    subtotal = serializers.SerializerMethodField()

    def get_subtotal(self, obj):
        return obj.subtotal()


class InvoiceSerializer(serializers.ModelSerializer):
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

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        invoice = Invoice.objects.create(**validated_data)

        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)

        invoice.calculate_totals()
        return invoice
    

class ReturnSerializer(serializers.ModelSerializer):
    class Meta:
        model = Returns_of_supplier
        fields = ["id","supplier" ,"purchase_item", "quantity", "return_reason", "created_at"]

    def validate(self, data):
        order_item = data.get("order_item") 
        if order_item:
           
            if not order_item.is_returnable:
                raise serializers.ValidationError("This item cannot be returned.")
    
        return data

    def create(self, validated_data):
        purchase_item = validated_data["purchase_item"]
        qty_to_return = validated_data["quantity"]

        # Create return record
        ret = Returns_of_supplier.objects.create(**validated_data)

        # Deduct quantity from the order item
        purchase_item.quantity -= qty_to_return
        if purchase_item.quantity == 0:
            purchase_item.delete()  # remove item if nothing left
        else:
            purchase_item.save()

        return ret
    
class VoucherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Voucher
        fields = "__all__"

    def validate(self, data):
        v_type = data.get("voucher_type")

        if v_type == "Supplier" and not data.get("supplier"):
            raise serializers.ValidationError("Supplier is required for Supplier Payment Voucher.")
        
        if v_type == "Expense" and (not data.get("category") or not data.get("recipient")):
            raise serializers.ValidationError("Category and Recipient are required for Expense Voucher.")

        return data
    
class SupplierReturnSerializer(serializers.ModelSerializer):

    class Meta:
        model = SupplierReturn
        fields = ['order', 'product', 'quantity', 'reason']

    def validate(self, data):
        order = data["order"]
        product = data["product"]
        quantity = data["quantity"]

        # check if order item exists
        try:
            order_item = OrderItem.objects.get(order=order, product=product)
        except OrderItem.DoesNotExist:
            raise serializers.ValidationError(
                {"product": "This product does not belong to the specified order."}
            )

        # check if return quantity valid
        if quantity > order_item.quantity:
            raise serializers.ValidationError(
                {"quantity": "Return quantity exceeds ordered quantity."}
            )

        return data

class SupplierReturnSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierReturn
        fields = ['order', 'product', 'quantity', 'reason']

    def validate(self, data):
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



class CustomerReturnSerializer(serializers.ModelSerializer):

    class Meta:
        model = CustomerReturn
        fields = ['order', 'product', 'quantity', 'reason']

    def validate(self, data):
        order = data["order"]
        product = data["product"]
        quantity = data["quantity"]

        # check if order item exists
        try:
            order_item = OrderItem.objects.get(order=order, product=product)
        except OrderItem.DoesNotExist:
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


