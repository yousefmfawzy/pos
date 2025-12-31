from django.db import models
from django_tenants.models import TenantMixin, DomainMixin
from datetime import timedelta
from django.utils import timezone
from django_tenants.utils import schema_context, get_public_schema_name



def default_extra_data():
    """
    Default values for enabled modules in a tenant.
    """
    return {
        "kitchen": False,
        "Delivery": False,
    }


class Currency(models.Model):
    """Currency model for managing tenant currencies."""
    code = models.CharField(max_length=10, unique=True, help_text="Currency code (e.g., USD, SAR, EUR)")
    name = models.CharField(max_length=100, help_text="Full currency name")
    symbol = models.CharField(max_length=10, help_text="Currency symbol (e.g., $, €, ر.س)")
    is_active = models.BooleanField(default=True, help_text="Whether this currency is active")

    class Meta:
        verbose_name = "Currency"
        verbose_name_plural = "Currencies"
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class Tenant(TenantMixin):
    arabic_name = models.CharField(max_length=100)
    english_name = models.CharField(max_length=100, blank=True)
    Commercial_Record = models.IntegerField(blank=True, null=True)
    Activity_Type = models.CharField(max_length=50, blank=True)
    Subscription_Price = models.DecimalField(max_digits=10, decimal_places=2,blank=True, null=True)
    Currency = models.ForeignKey(
        Currency,
        on_delete=models.SET_DEFAULT,
        default=None,
        null=True,
        blank=True,
        related_name='tenants',
        help_text="Tenant currency",
        db_column='currency_id'
    )
    subdomain = models.CharField(max_length=255, unique=True)
    Start_Date = models.DateField(auto_now_add=True, blank=True, null=True)
    End_Date = models.DateField(blank=True, null=True)
    on_trial = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    no_users = models.IntegerField(default=1)
    image = models.ImageField(upload_to='tenants/', blank=True, null=True)
    modules_enabled = models.JSONField(default=default_extra_data)
    no_branches = models.IntegerField(default=1)

    auto_create_schema = True

    def __str__(self):
        return self.arabic_name

    def save(self, *args, **kwargs):
        # Set default currency to USD if not set
        # #region agent log
        import json
        import os
        log_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), '.cursor', 'debug.log')
        try:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:66", "message": "Tenant.save() entry", "data": {"Currency_id": self.Currency_id, "Currency": str(self.Currency) if self.Currency else None, "has_Currency": hasattr(self, 'Currency')}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
        except Exception as e:
            try:
                with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:66", "message": "Tenant.save() entry (fallback)", "data": {"Currency_id": self.Currency_id, "Currency": str(self.Currency) if self.Currency else None, "error": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except: pass
        # #endregion
        
        if not self.Currency_id:
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:69", "message": "Currency_id is falsy, attempting to set default", "data": {"Currency_id": self.Currency_id, "Currency_id_type": str(type(self.Currency_id))}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except:
                try:
                    with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:69", "message": "Currency_id is falsy", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
            # #endregion
            currency_set = False
            try:
                with schema_context(get_public_schema_name()):
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:72", "message": "Inside schema_context, attempting to get USD", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:72", "message": "Inside schema_context", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
                    default_currency = Currency.objects.get(code='USD')
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:74", "message": "USD currency found", "data": {"currency_id": default_currency.id, "currency_code": default_currency.code}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:74", "message": "USD found", "data": {"currency_id": default_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
                    self.Currency = default_currency
                    currency_set = True
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:75", "message": "Currency assigned to self.Currency", "data": {"Currency_id": self.Currency_id, "Currency": str(self.Currency) if self.Currency else None}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:75", "message": "Currency assigned", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
            except Currency.DoesNotExist:
                # #region agent log
                try:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:76", "message": "USD currency DoesNotExist, attempting to create", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except:
                    try:
                        with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:76", "message": "USD DoesNotExist", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except: pass
                # #endregion
                 # If still no currency, try to create USD
                try:
                    with schema_context(get_public_schema_name()):
                        default_currency = Currency.objects.create(
                            code='USD',
                            name='US Dollar',
                            symbol='$',
                            is_active=True
                        )
                        self.Currency = default_currency
                        currency_set = True
                        # #region agent log
                        try:
                            with open(log_path, 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:87", "message": "USD currency created and assigned", "data": {"currency_id": default_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except:
                            try:
                                with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "tenants/models.py:87", "message": "USD created", "data": {"currency_id": default_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                            except: pass
                        # #endregion
                except Exception as e:      # Last resort: pass and let it fail if DB constraint requires it
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "tenants/models.py:88", "message": "Exception caught in currency creation, silently passing", "data": {"exception_type": str(type(e)), "exception_message": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                    except:
                        try:
                            with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "tenants/models.py:88", "message": "Exception in currency creation", "data": {"exception": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                    # #endregion
                    pass
        
        # Ensure Currency is set before save - critical check
        if not self.Currency_id:
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/models.py:95", "message": "CRITICAL: Currency_id still None before super().save()", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except:
                try:
                    with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/models.py:95", "message": "CRITICAL: Currency_id still None", "data": {}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
            # #endregion
            # Last resort: try to get ANY currency
            try:
                with schema_context(get_public_schema_name()):
                    any_currency = Currency.objects.first()
                    if any_currency:
                        self.Currency = any_currency
                        # #region agent log
                        try:
                            with open(log_path, 'a', encoding='utf-8') as f:
                                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/models.py:102", "message": "Last resort: assigned any currency", "data": {"currency_id": any_currency.id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                        except: pass
                        # #endregion
            except Exception as e:
                # #region agent log
                try:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "tenants/models.py:105", "message": "Last resort failed", "data": {"exception": str(e)}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
                # #endregion
                raise ValueError("Currency is required but could not be set automatically. Please ensure at least one Currency exists in the public schema.")
        else:
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:90", "message": "Currency_id is truthy, skipping default assignment", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except:
                try:
                    with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                        f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:90", "message": "Currency_id truthy", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
                except: pass
            # #endregion
        
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:90", "message": "Before super().save(), final Currency state", "data": {"Currency_id": self.Currency_id, "Currency": str(self.Currency) if self.Currency else None, "has_Currency": hasattr(self, 'Currency')}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
        except:
            try:
                with open('/tmp/debug.log', 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:90", "message": "Before super().save()", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except: pass
        # #endregion
        else:
            # #region agent log
            try:
                with open('d:\\projects\\pos\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:90", "message": "Currency_id is truthy, skipping default assignment", "data": {"Currency_id": self.Currency_id}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
            except: pass
            # #endregion
        
        # #region agent log
        try:
            with open('d:\\projects\\pos\\.cursor\\debug.log', 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "tenants/models.py:90", "message": "Before super().save(), final Currency state", "data": {"Currency_id": self.Currency_id, "Currency": str(self.Currency) if self.Currency else None, "has_Currency": hasattr(self, 'Currency')}, "timestamp": timezone.now().timestamp() * 1000}) + '\n')
        except: pass
        # #endregion
        super().save(*args, **kwargs)

    def check_and_deactivate(self):
        """
        Deactivates the tenant if the trial period or subscription has ended.
        """
        today = timezone.now().date()

        # Trial expiration check
        if self.on_trial and self.Start_Date and (self.Start_Date + timedelta(days=14) < today):
            self.is_active = False
            self.save(update_fields=["is_active"])

        # Subscription expiration check
        elif not self.on_trial and self.End_Date and self.End_Date < today:
            self.is_active = False
            self.save(update_fields=["is_active"])


class Domain(DomainMixin):
    """
    Domain model for linking subdomains to tenants.
    """
    pass


class Client(models.Model):
    tenant = models.ForeignKey(
        Tenant,
        related_name="clients",
        on_delete=models.CASCADE,
    )
    arabic_name = models.CharField(max_length=255, blank=True, null=True)
    english_name = models.CharField(max_length=255, blank=True)
    email = models.EmailField(unique=True, blank=True)
    phone = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"{self.arabic_name} ({self.tenant.subdomain})"



    
