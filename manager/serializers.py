from rest_framework import serializers
from .models import TenantCategory, TenantSubcategory
from django_tenants.utils import schema_context, get_public_schema_name


class BusinessCategoryReadSerializer(serializers.Serializer):
    """
    Serializer for reading BusinessCategory from public schema.
    Used for listing available business category templates.
    """
    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField(allow_null=True)
    is_active = serializers.BooleanField()

    def to_representation(self, instance):
        return {
            'id': instance.id,
            'name': instance.name,
            'description': instance.description,
            'is_active': instance.is_active
        }


class TenantCategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = TenantCategory
        fields = [
            'id', 'name', 'description', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

    

    def validate_business_category_id(self, value):
        """Validate that business_category_id exists in public schema"""
        if value:
            try:
                with schema_context(get_public_schema_name()):
                    from tenants.models import BusinessCategory
                    BusinessCategory.objects.get(id=value, is_active=True)
            except Exception:
                raise serializers.ValidationError(
                    "Invalid business category ID or category is not active."
                )
        return value
    
    def validate_name(self, value):
        """Ensure category name is unique within the tenant"""
        # Check if a category with this name already exists (excluding current instance if updating)
        queryset = TenantCategory.objects.filter(name__iexact=value.strip())
        
        # If updating, exclude the current instance
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        
        if queryset.exists():
            raise serializers.ValidationError(
                f"A category with the name '{value}' already exists in this tenant."
            )
        return value.strip()


    
class TenantSubcategorySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=TenantCategory.objects.filter(is_active=True),
        source='category',
        required=True,
    )
    
    products_count = serializers.SerializerMethodField()

    class Meta:
        model = TenantSubcategory
        fields = [
            'id', 'name',  'category_id', 'category_name',
            'description', 'is_active', 'products_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_products_count(self, obj):
        count = getattr(obj, 'annotated_products_count', None)
        if count is not None:
            return count
        return obj.products.count()

    def validate_name(self, value):
        """Ensure subcategory name is unique within the tenant"""
        queryset = TenantSubcategory.objects.filter(name__iexact=value.strip())
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError(
                f"A subcategory with the name '{value}' already exists."
            )
        return value.strip()

    def validate_category_id(self, value):
        """Validate that category is active"""
        if value and not value.is_active:
            raise serializers.ValidationError(
                "Cannot assign subcategory to an inactive category."
            )
        return value