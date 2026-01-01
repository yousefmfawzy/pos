from rest_framework import serializers
from .models import TenantCategory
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