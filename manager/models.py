from django.db import models
from django_tenants.utils import schema_context, get_public_schema_name


class TenantCategory(models.Model):
    """
    Tenant-specific category model.
    Each tenant can create their own categories for organizing products.
    Managers can optionally link to a BusinessCategory template for reference.
    """
    name = models.CharField(max_length=255, help_text="Category name", unique=True)
    description = models.TextField(blank=True, null=True, help_text="Optional description")
    is_active = models.BooleanField(default=True, help_text="Whether this category is active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        ordering = ['name']
        # Ensure unique category names per tenant (tenant isolation handled by schema)

    def __str__(self):
        return self.name

    @property
    def business_category(self):
        """Get BusinessCategory from public schema if business_category_id is set"""
        if not self.business_category_id:
            return None
        try:
            with schema_context(get_public_schema_name()):
                from tenants.models import BusinessCategory
                return BusinessCategory.objects.get(id=self.business_category_id)
        except Exception:
            return None