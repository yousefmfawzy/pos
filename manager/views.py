from django.db.models import Count
from django.shortcuts import render

# Create your views here.
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from tenantusers.authentication import TenantJWTAuthentication
from tenantusers.permissions import IsManager
from django_tenants.utils import schema_context, get_public_schema_name
from .models import TenantCategory, TenantSubcategory
from .serializers import TenantCategorySerializer, BusinessCategoryReadSerializer, TenantSubcategorySerializer


class TenantCategoryListCreateView(generics.ListCreateAPIView):
    """
    GET /manager/categories/ - List categories for current tenant (Manager)
    POST /manager/categories/ - Create new category (Manager)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = TenantCategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return TenantCategory.objects.filter(is_active=True).order_by('name')

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        name = serializer.validated_data.get('name')
    
        # Check if a category with this name already exists
        if TenantCategory.objects.filter(name__iexact=name.strip()).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                {'name': [f"A category with the name '{name}' already exists."]}
            )
    
        serializer.save()


class TenantCategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET /manager/categories/<id>/ - Get category details
    PUT/PATCH /manager/categories/<id>/ - Update category (Manager)
    DELETE /manager/categories/<id>/ - Delete category (Manager)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = TenantCategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return TenantCategory.objects.all()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsManager()]

    def perform_destroy(self, instance):
        """Soft delete by setting is_active=False"""
        instance.is_active = False
        instance.save()
    


class TenantSubcategoryListCreateView(generics.ListCreateAPIView):
    """
    GET /manager/subcategories/ - List subcategories for current tenant
    POST /manager/subcategories/ - Create new subcategory (Manager)
    Query params: ?category=<category_id> to filter by category
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = TenantSubcategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            TenantSubcategory.objects.select_related('category')
            .annotate(annotated_products_count=Count('products'))
            .all()
        )
        category_id = self.request.query_params.get('category', None)
        if category_id:
            queryset = queryset.filter(category_id=category_id)
        return queryset.filter(is_active=True).order_by('category__name', 'name')

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        name = serializer.validated_data.get('name')
        category = serializer.validated_data.get('category')
        
        # Check if a subcategory with this name already exists in this category
        if TenantSubcategory.objects.filter(
            name__iexact=name.strip(),
            category=category
        ).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                {'name': [f"A subcategory with the name '{name}' already exists in this category."]}
            )
        
        serializer.save()


class TenantSubcategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET /manager/subcategories/<id>/ - Get subcategory details
    PUT/PATCH /manager/subcategories/<id>/ - Update subcategory (Manager)
    DELETE /manager/subcategories/<id>/ - Delete subcategory (Manager)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = TenantSubcategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            TenantSubcategory.objects.select_related('category')
            .annotate(annotated_products_count=Count('products'))
            .all()
        )

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsManager()]

    def perform_destroy(self, instance):
        """Soft delete by setting is_active=False"""
        instance.is_active = False
        instance.save()


class BusinessCategoryListView(generics.ListAPIView):
    """
    GET /seller/business-categories/ - List available business categories to use as templates (Manager)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = BusinessCategoryReadSerializer
    permission_classes = [IsAuthenticated, IsManager]

    def get_queryset(self):
        """Get business categories from public schema"""
        with schema_context(get_public_schema_name()):
            from tenants.models import BusinessCategory
            return BusinessCategory.objects.filter(is_active=True).order_by('name')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)