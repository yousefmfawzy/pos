from django.db import models
from sales.models import OrderItem,Product,Order, PaymentMethod
# Create your models here.

class Customer (models.Model):
    customer_name = models.CharField(max_length=100, blank=True, null=True)
    customer_email = models.EmailField(max_length=100, blank=True, null=True)
    customer_phone = models.IntegerField()
    customer_address = models.CharField(max_length=100, blank=True, null=True)
    customer_BD = models.DateField(blank = True,null=True)
    connect_way = models.CharField(max_length=100,blank = True)
    status = models.CharField(max_length=100,choices=[('active','Active'),('inactive','InActive')],blank = True)
    VIP = models.BooleanField(default= False,blank = True)
    notes = models.TextField(blank = True)
    def __str__ (self):
        return self.customer_name


    
class Invoice (models.Model):
    order = models.ForeignKey(Order,on_delete=models.PROTECT,blank = True, null = True)
    issue_date = models.DateField(auto_now_add=True)
    due_date = models.DateField(auto_now_add=True)
    customer_name = models.CharField(max_length=255)
    customer_phone = models.CharField(max_length=30)
    notes = models.TextField(blank = True)
    payment_method = models.ForeignKey(
            PaymentMethod,
            on_delete=models.SET_NULL,
            null=True,
            blank=True,
            related_name='customer_invoices',
            help_text="Payment method used for this invoice"
        )   
    status = models.CharField(max_length=100,null=True,blank = True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank = True, null = True)
    tax = models.DecimalField(max_digits=5, decimal_places=2, default=0,blank=True,null=True)  # percentage %
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank = True, null = True)


    def __str__ (self):
        return f'{self.customer_name} {self.issue_date} {self.due_date}'

class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, help_text="Product price when the invoice was created"
    )

    def save(self, *args, **kwargs):
        if self.unit_price is None:
            self.unit_price = self.product.price
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.english_name} x {self.quantity}"
    
    
class Returns_of_customer (models.Model):
    customer = models.ForeignKey(Customer,on_delete=models.PROTECT, null=True, blank=True)
    order_item = models.ForeignKey(OrderItem, on_delete=models.SET_NULL, null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name="customer_returns")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name="customer_returns")
    quantity = models.IntegerField()
    return_reason = models.CharField(max_length=255)
    description = models.TextField(blank =True)
    created_at = models.DateTimeField(auto_now_add=True,blank = True, null = True)
    





