from django.db import models
from django_tenants.models import TenantMixin, DomainMixin
from datetime import timedelta
from django.utils import timezone
from django_tenants.utils import schema_context, get_public_schema_name
import json
import os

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
        null=False,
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
        if not self.Currency_id:
            try:
                with schema_context(get_public_schema_name()):
                    # Try to get USD (regardless of is_active status)
                    try:
                        default_currency = Currency.objects.get(code='USD')
                    except Currency.DoesNotExist:
                        # If USD doesn't exist, try any currency
                        default_currency = Currency.objects.first()
                        if not default_currency:
                            # Last resort: create USD
                            default_currency = Currency.objects.create(
                                code='USD',
                                name='US Dollar',
                                symbol='$',
                                is_active=True
                            )
                    self.Currency = default_currency
            except Exception as e:
                # If we still don't have a currency, raise an error
                raise ValueError(
                    f"Currency is required but could not be set automatically: {e}. "
                    "Please ensure at least one Currency exists in the public schema."
                )
        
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



class MeasureUnit(models.Model):
    """Measure Unit model for managing measurement units per tenant."""
    name = models.CharField(max_length=255, help_text="Full name of the measure unit (e.g., 'Kilogram', 'Liter', 'Piece')")
    abbreviation = models.CharField(max_length=50, unique=True, help_text="Abbreviation (e.g., 'kg', 'L', 'pcs')")
    is_active = models.BooleanField(default=True, help_text="Whether this measure unit is active")

    class Meta:
        verbose_name = "Measure Unit"
        verbose_name_plural = "Measure Units"
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.abbreviation})"


class BusinessCategory(models.Model):
    """
    Business Category model for public schema.
    These are template categories that managers can use as references
    when creating their own tenant-specific categories.
    """
    name = models.CharField(max_length=255, unique=True, help_text="Category name (e.g., 'Restaurant', 'Retail', 'Cafe')")
    description = models.TextField(blank=True, null=True, help_text="Optional description")
    is_active = models.BooleanField(default=True, help_text="Whether this category template is active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Business Category"
        verbose_name_plural = "Business Categories"
        ordering = ['name']

    def __str__(self):
        return self.name