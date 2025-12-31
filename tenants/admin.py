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
        # #region agent log
        import json
        import os
        from django.utils import timezone
        log_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), '.cursor', 'debug.log')
        try:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:22", "message": "TenantAdmin.save_model() entry", "data": {"Currency_id": obj.Currency_id, "Currency": str(obj.Currency) if obj.Currency else None, "change": change, "form_data": dict(form.cleaned_data) if hasattr(form, 'cleaned_data') else {}}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
        except Exception as e:
            try:
                with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:22", "message": "TenantAdmin.save_model() entry (fallback)", "data": {"Currency_id": obj.Currency_id, "error": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except: pass
        # #endregion
        # If currency is not set, try to get USD as default
        if not obj.Currency_id:
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:25", "message": "Admin: Currency_id is falsy, attempting to set default", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except:
                try:
                    with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:25", "message": "Admin: Currency_id falsy", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
            # #endregion
            try:
                with schema_context(get_public_schema_name()):
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:27", "message": "Admin: Inside schema_context, attempting to get USD with is_active=True", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:27", "message": "Admin: Inside schema_context", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
                    default_currency = Currency.objects.get(code='USD', is_active=True)
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:28", "message": "Admin: USD currency found", "data": {"currency_id": default_currency.id, "currency_code": default_currency.code}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:28", "message": "Admin: USD found", "data": {"currency_id": default_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
                    obj.Currency = default_currency
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:29", "message": "Admin: Currency assigned to obj.Currency", "data": {"Currency_id": obj.Currency_id, "Currency": str(obj.Currency) if obj.Currency else None}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:29", "message": "Admin: Currency assigned", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
            except Currency.DoesNotExist:
                # #region agent log
                try:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:85", "message": "Admin: USD currency DoesNotExist, trying alternatives", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except:
                    try:
                        with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:85", "message": "Admin: USD DoesNotExist", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except: pass
                # #endregion
                # Try to get any active currency first
                try:
                    with schema_context(get_public_schema_name()):
                        default_currency = Currency.objects.filter(is_active=True).first()
                        if default_currency:
                            obj.Currency = default_currency
                            # #region agent log
                            try:
                                with open(log_path, 'a', encoding='utf-8') as f:
                                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:99", "message": "Admin: Alternative active currency found and assigned", "data": {"currency_id": default_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                            except: pass
                            # #endregion
                        else:
                            # Create USD if no currencies exist
                            default_currency = Currency.objects.create(
                                code='USD',
                                name='US Dollar',
                                symbol='$',
                                is_active=True
                            )
                            obj.Currency = default_currency
                            # #region agent log
                            try:
                                with open(log_path, 'a', encoding='utf-8') as f:
                                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/admin.py:113", "message": "Admin: USD currency created and assigned", "data": {"currency_id": default_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                            except: pass
                            # #endregion
                except Exception as e:
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "tenants/admin.py:118", "message": "Admin: Exception in alternative currency lookup/creation", "data": {"exception": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except: pass
                    # #endregion
                    # Don't pass silently - let it fall through to critical check
                    pass
            except Exception as e:
                # #region agent log
                try:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "tenants/admin.py:125", "message": "Admin: Exception in USD lookup", "data": {"exception": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
                # #endregion
                # Don't pass silently - let it fall through to critical check
                pass
        else:
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:51", "message": "Admin: Currency_id is truthy, skipping default assignment", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except:
                try:
                    with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:51", "message": "Admin: Currency_id truthy", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
            # #endregion
        
        # Ensure Currency is set before calling super().save_model()
        if not obj.Currency_id:
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/admin.py:130", "message": "CRITICAL: Admin Currency_id still None before super().save_model()", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except:
                try:
                    with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/admin.py:130", "message": "CRITICAL: Admin Currency_id still None", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
            # #endregion
            # Last resort: try to get ANY currency (active or inactive)
            currency_found = False
            try:
                with schema_context(get_public_schema_name()):
                    # Try active first
                    any_currency = Currency.objects.filter(is_active=True).first()
                    if not any_currency:
                        # If no active, get any currency
                        any_currency = Currency.objects.first()
                    if any_currency:
                        obj.Currency = any_currency
                        currency_found = True
                        # #region agent log
                        try:
                            with open(log_path, 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/admin.py:145", "message": "Admin: Last resort - assigned any currency", "data": {"currency_id": any_currency.id, "currency_code": any_currency.code}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                        # #endregion
            except Exception as e:
                # #region agent log
                try:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/admin.py:150", "message": "Admin: Last resort failed", "data": {"exception": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
                # #endregion
                currency_found = False
            
            if not currency_found or not obj.Currency_id:
                # #region agent log
                try:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/admin.py:155", "message": "CRITICAL: Admin cannot proceed without Currency", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
                # #endregion
                raise ValueError(
                    "Currency is required but could not be set automatically. "
                    "Please ensure at least one Currency exists in the public schema. "
                    "The database requires Currency to be NOT NULL."
                )
        
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:130", "message": "Admin: Before super().save_model(), final Currency state", "data": {"Currency_id": obj.Currency_id, "Currency": str(obj.Currency) if obj.Currency else None}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
        except:
            try:
                with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "tenants/admin.py:130", "message": "Admin: Before super().save_model()", "data": {"Currency_id": obj.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except: pass
        # #endregion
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

