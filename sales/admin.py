from django.contrib import admin
from .models import (Product,
                    Voucher,
                    Supplier,
                    Order,
                    OrderItem,
                    Receipt,
                    Invoice,
                    InvoiceItem,
                    Supplier,
                    PurchaseOrder,
                    PurchaseOrderItem,
                    Returns_of_supplier,
                    SupplierReturn,
                    CustomerReturn,
                    PaymentMethod
                     )

admin.site.register(Product)
admin.site.register(Supplier)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(Receipt)
admin.site.register(PurchaseOrder)
admin.site.register(PurchaseOrderItem)
admin.site.register(Invoice)
admin.site.register(InvoiceItem)
admin.site.register(Returns_of_supplier)
admin.site.register(Voucher)
admin.site.register(SupplierReturn)
admin.site.register(CustomerReturn)


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_active', 'display_order', 'requires_confirmation', 'created_at']
    list_filter = ['is_active', 'requires_confirmation', 'created_at']
    search_fields = ['name', 'code']
    ordering = ['display_order', 'name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code', 'description')
        }),
        ('Display Settings', {
            'fields': ('display_order', 'icon', 'is_active')
        }),
        ('Configuration', {
            'fields': ('requires_confirmation',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )





 