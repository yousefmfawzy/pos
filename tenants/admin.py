from django.contrib import admin
from django_tenants.utils import schema_context, get_public_schema_name
from .models import Tenant, Domain, Client, Currency


@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'symbol', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'name')
    ordering = ('code',)
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ("arabic_name", "End_Date", "on_trial", "is_active", "Activity_Type", "Currency")
    
    def save_model(self, request, obj, form, change):
        """Ensure currency is set before saving."""
        # If currency is not set, try to get USD as default
        if not obj.Currency_id:
            try:
                with schema_context(get_public_schema_name()):
                    default_currency = Currency.objects.get(code='USD', is_active=True)
                    obj.Currency = default_currency
            except Currency.DoesNotExist:
                # If USD doesn't exist, try to get any active currency
                try:
                    with schema_context(get_public_schema_name()):
                        default_currency = Currency.objects.filter(is_active=True).first()
                        if default_currency:
                            obj.Currency = default_currency
                        else:
                            # Create USD if no currencies exist
                            default_currency = Currency.objects.create(
                                code='USD',
                                name='US Dollar',
                                symbol='$',
                                is_active=True
                            )
                            obj.Currency = default_currency
                except Exception as e:
                    # Log the error but let the model's save() handle it
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.error(f"Failed to set default currency in admin: {e}")
        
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

