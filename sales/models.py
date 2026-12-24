from django.db import models
from django.contrib.postgres.fields import ArrayField
from tenantusers.models import TenantUser
from django.utils import timezone
from tenants.models import MeasureUnit
from manager.models import TenantCategory
# from customer.models import Customer
from decimal import Decimal




class PaymentMethod(models.Model):
    """
    Payment Method model for managing payment options per tenant.
    Each tenant can have their own set of payment methods.
    Note: In django-tenants, each tenant schema is isolated, so payment methods
    are automatically scoped to the current tenant's schema.
    """
    name = models.CharField(max_length=255, help_text="Display name (e.g., 'Cash', 'Credit Card', 'KNET')")
    code = models.CharField(max_length=100, unique=True, help_text="Internal code/identifier (e.g., 'cash', 'card', 'knet')")
    description = models.TextField(blank=True, null=True, help_text="Optional description")
    is_active = models.BooleanField(default=True, help_text="Enable/disable payment method")
    display_order = models.IntegerField(default=0, help_text="Order for display in frontend")
    requires_confirmation = models.BooleanField(default=False, help_text="Whether payment requires manual confirmation")
    icon = models.CharField(max_length=100, blank=True, null=True, help_text="Icon name or class for frontend display")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = "Payment Method"
        verbose_name_plural = "Payment Methods"

    def __str__(self):
        return f"{self.name} ({self.code})"




#-----------------------------------(supplier)--------------------------------

class Supplier (models.Model):
    STATUS_CHOICES = [
        ("Active", "Active"),
        ("Inactive", "Inactive"),
    ]

    supplier_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20)
    contact_person = models.CharField(max_length=255)
    company = models.CharField(max_length=255, blank=True, null=True)
    join_date = models.DateField()
    address = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Active")
    rating = models.IntegerField(default=0)
    payment_terms = models.CharField(max_length=100, default="30 days")
    credit_limit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)  # auto record creation
    updated_at = models.DateTimeField(auto_now=True)      # auto record update

    def __str__(self):
        return f"{self.supplier_name} ({self.company})"

#-----------------------------------(product)--------------------------------
class Product(models.Model):
    arabic_name = models.CharField(max_length=255,unique=True)
    english_name = models.CharField(max_length=255,unique=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        TenantCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        help_text="Product category"
    )
    subcategory = models.ForeignKey(
        'manager.TenantSubcategory',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        help_text="Product subcategory"
    )

    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='items/', blank=True)
    product_no = models.IntegerField(blank = True, null=True)
    barcode = models.IntegerField(blank=True ,null=True,unique=True)
    current_stock = models.IntegerField()
    min_stock = models.IntegerField()
    unit_size = models.DecimalField(max_digits=10, decimal_places=2)
    unit_type = models.ForeignKey(
        MeasureUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        help_text="Measurement unit for this product"
    )
    status = models.CharField(max_length=255,default='In Stock')
    Supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL,blank=True,null=True)
    suspended =  models.BooleanField(blank= True, null = True,default= False)


    def __str__(self):
        return f"{self.arabic_name} {self.price}"
#----------------------------------------------------------------------------------------------


class Order (models.Model):
    CANCELLED_STATUS = "cancelled"
    CANCELLED_STATUS_VALUES = ("cancelled", "canceled")
    CANCELLED_Q = models.Q(status__iregex=r"^\s*cancell?ed\s*$")

    customer = models.ForeignKey("customer.Customer", on_delete=models.PROTECT,null = True)
    seller = models.ForeignKey(TenantUser, on_delete=models.PROTECT)

    status = models.CharField(max_length=250)
    payment_type = models.ForeignKey(
        PaymentMethod, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='orders',
        help_text="Payment method used for this order"
    )
    date = models.DateTimeField(auto_now_add=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank = True, null = True)
    delivery_option = models.CharField(max_length=100, blank=True, null=True)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank = True, null = True)
    kitchen_notes = models.TextField(blank=True, null=True)
    general_notes = models.TextField(blank=True, null=True)
    @staticmethod
    def is_cancelled_status(value):
        return isinstance(value, str) and value.strip().lower() in Order.CANCELLED_STATUS_VALUES

    @property
    def is_cancelled(self):
        return self.is_cancelled_status(self.status)

    def items_subtotal(self):
        return sum((item.quantity * item.unit_price for item in self.items.all()), Decimal("0"))

    def recalculate_totals(self):
        """Recalculate subtotal and total_amount from the order lines and their sale prices."""
        self.refresh_from_db()
        self.subtotal = self.items_subtotal()
        # A return can leave less than the discount. The total never goes below zero.
        self.total_amount = max(self.subtotal - (self.discount or Decimal("0")), Decimal("0"))
        self.save(update_fields=["subtotal", "total_amount"])






class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, help_text="Product price at the time of the sale"
    )
    is_returned = models.BooleanField(default=False, blank=True, null=True)

    def save(self, *args, **kwargs):
        if self.unit_price is None:
            self.unit_price = self.product.price
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.id} --> {self.quantity} x {self.product}"

class Receipt (models.Model):
    type = models.CharField(max_length=30,choices=[('Customer','Customer'),('Other','Other')])
    received_from = models.CharField(max_length=255)
    receipt_number = models.IntegerField(blank = True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paymant_way = models.CharField(max_length=30)
    check_no = models.IntegerField(blank = True,null = True)
    on_bank = models.CharField(max_length = 255)
    purpose = models.TextField(blank=True)
    receiver = models.CharField(max_length = 255)
    date = models.DateTimeField(auto_now_add=True)
    attachment = models.FileField(upload_to="uploads/")
    


class PurchaseOrder(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True)
    expected_delivery = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=[('Pending', 'Pending'), ('Confirmed', 'Confirmed'), ('Delivered', 'Delivered'),('Cancelled','Cancelled')],
        default='Pending'
    )
    notes = models.TextField(blank=True, null=True)
    # total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return f"PO-{self.id} ({self.status})"


class PurchaseOrderItem(models.Model):
    purchase_order = models.ForeignKey(PurchaseOrder, related_name="items", on_delete=models.CASCADE)
    item_name = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    barcode = models.IntegerField(blank=True, null=True,unique=True)

    def save(self, *args, **kwargs):
        self.subtotal = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.item_name} x {self.quantity}"



class Invoice(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Paid', 'Paid'),
        ('Cancelled', 'Cancelled'),
        ('overdue', 'overdue')
    ]

    

    supplier = models.ForeignKey("Supplier", on_delete=models.PROTECT, related_name="invoices")
    order_id = models.CharField(max_length=100, blank=True, null=True)
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    payment_method = models.ForeignKey(
        PaymentMethod,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='supplier_invoices',
        help_text="Payment method used for this invoice"
    )
    notes = models.TextField(blank=True, null=True)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=5, decimal_places=2, default=0)  # percentage %
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Invoice #{self.id} - {self.supplier.supplier_name}"


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    item_name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def subtotal(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return f"{self.item_name} ({self.quantity}x)"
    
class Returns_of_supplier (models.Model):
    supplier = models.ForeignKey(Supplier,on_delete=models.PROTECT)
    purchase_item = models.ForeignKey(PurchaseOrderItem,on_delete = models.CASCADE)
    invoice = models.ForeignKey(Invoice,on_delete = models.CASCADE,blank = True, null = True)
    return_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=[('Pending', 'Pending'), ('Approved', 'Approved'), ('Rejected', 'Rejected')], default='Pending')
    refund_method = models.CharField(max_length=100, choices=[('Cash', 'Cash'), ('Bank Transfer', 'Bank Transfer'), ('Check', 'Check')], default='Cash')
    quantity = models.IntegerField()
    return_reason = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True,blank = True, null = True)
    notes = models.TextField(blank=True, null=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0,blank = True, null = True)


class Voucher(models.Model):
    VOUCHER_TYPES = [
        ('Supplier', 'Supplier Payment'),
        ('Expense', 'Expense Payment'),
    ]

    

    voucher_number = models.CharField(max_length=100, unique=True)
    voucher_type = models.CharField(max_length=20, choices=VOUCHER_TYPES)

    date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    
    payment_method = models.ForeignKey(
        PaymentMethod,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vouchers',
        help_text="Payment method used for this voucher"
    )
    # Supplier voucher
    supplier = models.ForeignKey("Supplier", on_delete=models.PROTECT, null=True, blank=True)

    # Expense voucher
    category = models.CharField(max_length=50, null=True, blank=True)
    recipient = models.CharField(max_length=255, null=True, blank=True)

    description = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    attachment = models.FileField(upload_to="vouchers/", blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.voucher_type} Voucher {self.voucher_number} - {self.amount}"

class SupplierReturn (models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE)
    product = models.ForeignKey(PurchaseOrderItem, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    return_date = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True, null=True)


    def __str__(self):
        return f"Return on {self.return_date}"
    

class CustomerReturn (models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    return_date = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True, null=True)


    def __str__(self):
        return f"Return on {self.return_date}"






