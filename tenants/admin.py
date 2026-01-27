from django.contrib import admin
from django_tenants.utils import schema_context, get_public_schema_name
from .models import Tenant, Domain, Client, Currency, MeasureUnit
from .models import BusinessCategory


# ... existing code ...

@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'symbol', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'name')
    ordering = ('code',)
    
    def get_queryset(self, request):
        """Ensure Currency is queried from public schema."""
        from django_tenants.utils import schema_context, get_public_schema_name
        with schema_context(get_public_schema_name()):
            return super().get_queryset(request)
    
    def save_model(self, request, obj, form, change):
        """Save currency in public schema."""
        from django_tenants.utils import schema_context, get_public_schema_name
        with schema_context(get_public_schema_name()):
            super().save_model(request, obj, form, change)

@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ("arabic_name", "End_Date", "on_trial", "is_active", "Activity_Type", "Currency")
      
    def save_model(self, request, obj, form, change):
        """Ensure currency is set before saving."""
        # If currency is not set, try to get USD as default
        if not obj.Currency_id:
            try:
                with schema_context(get_public_schema_name()):
                    # Try to get USD (don't filter by is_active)
                    try:
                        default_currency = Currency.objects.get(code='USD')
                    except Currency.DoesNotExist:
                        # If USD doesn't exist, try any active currency
                        default_currency = Currency.objects.filter(is_active=True).first()
                        if not default_currency:
                            # Try any currency
                            default_currency = Currency.objects.first()
                            if not default_currency:
                                # Create USD if no currencies exist
                                default_currency = Currency.objects.create(
                                    code='USD',
                                    name='US Dollar',
                                    symbol='$',
                                    is_active=True
                                )
                    obj.Currency = default_currency
            except Exception as e:
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Failed to set default currency in admin: {e}")
                # Re-raise to prevent saving without currency
                raise ValueError(
                    f"Currency is required but could not be set automatically: {e}. "
                    "Please ensure at least one Currency exists in the public schema."
                )
        
        super().save_model(request, obj, form, change)

   

@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ("domain", "tenant", "is_primary")




class ClientAdmin(admin.ModelAdmin):
    list_display = ('arabic_name', 'english_name', 'email', 'tenant','phone')
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, 'tenant'):
            return qs.filter(tenant=request.user.tenant)
    
        return qs

admin.site.register(Client, ClientAdmin)

@admin.register(MeasureUnit)
class MeasureUnitAdmin(admin.ModelAdmin):
    list_display = ('name', 'abbreviation', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'abbreviation')
    ordering = ('name',)
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs


@admin.register(BusinessCategory)
class BusinessCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at']