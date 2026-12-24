from rest_framework import generics, permissions
from rest_framework.decorators import api_view ,permission_classes

from tenantusers.models import TenantUser
from .models import Tenant, Domain, Client, Currency, MeasureUnit
from . import serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth.hashers import make_password
from rest_framework.permissions import IsAuthenticated,IsAdminUser
from rest_framework import status, generics,permissions
from django_tenants.utils import get_tenant_model, get_public_schema_name, schema_context
import logging
from .permissions import IsSaaSAdmin
from .authentication import TenantAwareJWTAuthentication


logger = logging.getLogger(__name__)


class CurrencyListCreateView(generics.ListCreateAPIView):
    """List all currencies or create a new currency."""
    serializer_class = serializers.CurrencySerializer
    permission_classes = [permissions.IsAuthenticated, IsSaaSAdmin]
    
    def get_queryset(self):
        """Ensure Currency is queried from public schema."""
        with schema_context(get_public_schema_name()):
            return Currency.objects.filter(is_active=True)  # Only show active currencies
    
    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsSaaSAdmin()]  # Only SaaS admin can create
        if self.request.method == "GET":
            return [permissions.IsAuthenticated()]  # Any authenticated user can list
        return [permissions.IsAuthenticated()]
    
    def create(self, request, *args, **kwargs):
        """Create currency in public schema."""
        with schema_context(get_public_schema_name()):
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)




# Add this new view class
class TenantCurrencyListView(generics.ListAPIView):
    """
    List all active currencies for tenant users.
    This endpoint is accessible from tenant schemas.
    """
    serializer_class = serializers.CurrencySerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Get currencies from public schema."""
        with schema_context(get_public_schema_name()):
            return Currency.objects.filter(is_active=True).order_by('code')

            
class CurrencyDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a currency."""
    serializer_class = serializers.CurrencySerializer
    permission_classes = [permissions.IsAuthenticated, IsSaaSAdmin]
    
    def get_queryset(self):
        """Ensure Currency is queried from public schema."""
        with schema_context(get_public_schema_name()):
            return Currency.objects.all()
    
    def get_object(self):
        """Get currency object from public schema."""
        with schema_context(get_public_schema_name()):
            return super().get_object()
    
    def get_permissions(self):
        if self.request.method in {"PATCH", "PUT", "DELETE"}:
            return [permissions.IsAuthenticated(), IsSaaSAdmin()]  # Only SaaS admin can modify
        if self.request.method == "GET":
            return [permissions.IsAuthenticated()]  # Any authenticated user can view
        return [permissions.IsAuthenticated()]
    
    def update(self, request, *args, **kwargs):
        """Update currency in public schema."""
        with schema_context(get_public_schema_name()):
            partial = kwargs.pop('partial', False)
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data)
    
    def destroy(self, request, *args, **kwargs):
        """Soft delete by setting is_active=False."""
        with schema_context(get_public_schema_name()):
            instance = self.get_object()
            currency_code = instance.code
            instance.is_active = False
            instance.save()
            return Response(
                {
                    "message": f"Currency {currency_code} (ID: {instance.id}) has been removed (deactivated).",
                    "id": instance.id,
                    "code": currency_code,
                    "is_active": False
                },
                status=status.HTTP_200_OK
            )


class TenantListCreateView(generics.ListCreateAPIView):

    serializer_class = serializers.TenantSerializer
    permission_classes = [permissions.IsAuthenticated,permissions.IsAdminUser]
    
    def get_queryset(self):
        """Exclude the public tenant from the listing."""
        # Use get_public_schema_name() to get the exact public schema name
        public_schema = get_public_schema_name()
        # Exclude by both schema_name and subdomain for safety
        return Tenant.objects.exclude(
            schema_name=public_schema
        ).exclude(
            subdomain='public'
        )
    
    def get_permissions(self):
        """Allow anonymous POST for new client registration."""
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        if self.request.method == "GET":
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]
    
     
    def create(self, request, *args, **kwargs):
        """Override create to add better error handling."""
        try:
            return super().create(request, *args, **kwargs)
        except Exception as e:
            import traceback
            error_details = str(e)
            traceback_str = traceback.format_exc()
            logger.error(f"Error creating tenant: {error_details}\n{traceback_str}")
            return Response(
                {"error": f"Failed to create tenant: {error_details}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class TenantDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve tenant by ID. GET allows any user in that tenant; modify requires admin."""

    queryset = Tenant.objects.all()
    serializer_class = serializers.TenantSerializer
    authentication_classes = [TenantAwareJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.IsAuthenticated()]  # Any tenant user in that tenant
        return [permissions.IsAuthenticated(), permissions.IsAdminUser()]

    def get_queryset(self):
        with schema_context(get_public_schema_name()):
            return Tenant.objects.all()



class DominListCreateView(generics.ListCreateAPIView):
    """List domains or create a new one."""

    queryset = Domain.objects.all()
    serializer_class = serializers.DomainSerializer
    permission_classes = [permissions.IsAuthenticated, IsSaaSAdmin]



Tenant = get_tenant_model()


class CreateClientFromSaaS(APIView):
    """
    Create a client inside a tenant schema (from SaaS admin).
    """
    permission_classes = [permissions.IsAuthenticated, permissions.IsAdminUser]

    def post(self, request, *args, **kwargs):
        schema_name = request.data.get("schema")
        required_fields = ["arabic_name", "english_name", "email", "phone"]

        # ✅ Validate schema name
        if not schema_name:
            return Response({"error": "schema is required"}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Validate required fields
        missing = [f for f in required_fields if f not in request.data]
        if missing:
            return Response({"error": f"Missing fields: {', '.join(missing)}"}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Step 1: Get tenant
        try:
            with schema_context(get_public_schema_name()):
                tenant = Tenant.objects.get(schema_name=schema_name)
        except Tenant.DoesNotExist:
            return Response({"error": f"Tenant '{schema_name}' not found"}, status=status.HTTP_404_NOT_FOUND)

        # ✅ Step 2: Create client inside tenant schema
        try:
            with schema_context(schema_name):
                client = Client.objects.create(
                    tenant_id=tenant.id,
                    arabic_name=request.data["arabic_name"],
                    english_name=request.data["english_name"],
                    email=request.data["email"],
                    phone=request.data["phone"],
                )

            return Response(
                {
                    "message": f"Client created successfully in tenant '{schema_name}'",
                    "id": client.id,
                    "tenant_id": tenant.id,
                },
                status=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ================================================================
# 📋 LIST CLIENTS
# ================================================================
@api_view(["GET"])
@permission_classes([IsAdminUser])
def list_clients(request):
    tenant = request.query_params.get("tenant")
    if not tenant:
        return Response({"error": "tenant_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    clients = Client.objects.filter(tenant=tenant)
    serializer = serializers.ClientSerializer(clients, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)

# ================================================================
# 👁️ RETRIEVE ONE CLIENT
# ================================================================
@api_view(["GET"])
@permission_classes([IsAdminUser])
def retrieve_client(request, client_id):
    tenant = request.query_params.get("tenant")
    if not tenant:
        return Response({"error": "tenant_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    client = Client.objects.filter(tenant=tenant, id=client_id).first()
    if not client:
        return Response({"error": "Client not found"}, status=status.HTTP_404_NOT_FOUND)

    serializer = serializers.ClientSerializer(client)
    return Response(serializer.data, status=status.HTTP_200_OK)


# ================================================================
# ✏️ CREATE CLIENT
# ================================================================
@api_view(["POST"])
@permission_classes([IsAdminUser])
def create_client(request):
    tenant = request.data.get("tenant")
    required_fields = ["arabic_name", "english_name", "email", "phone"]

    if not tenant:
        return Response({"error": "tenant_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    missing = [f for f in required_fields if f not in request.data]
    if missing:
        return Response({"error": f"Missing fields: {', '.join(missing)}"}, status=status.HTTP_400_BAD_REQUEST)

    # تحقق من وجود tenant
    tenant = Tenant.objects.filter(id=tenant).first()
    if not tenant:
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    client = Client.objects.create(
        tenant=tenant,
        arabic_name=request.data["arabic_name"],
        english_name=request.data["english_name"],
        email=request.data["email"],
        phone=request.data["phone"],
    )

    serializer = serializers.ClientSerializer(client)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


# ================================================================
# ✏️ UPDATE CLIENT
# ================================================================
@api_view(["PUT", "PATCH"])
@permission_classes([IsAdminUser])
def update_client(request, client_id):
    tenant = request.data.get("tenant")
    if not tenant:
        return Response({"error": "tenant_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    client = Client.objects.filter(tenant=tenant, id=client_id).first()
    if not client:
        return Response({"error": "Client not found"}, status=status.HTTP_404_NOT_FOUND)

    serializer = serializers.ClientSerializer(client, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ================================================================
# ❌ DELETE CLIENT
# ================================================================
@api_view(["DELETE"])
@permission_classes([IsAdminUser])
def delete_client(request, client_id):
    tenant = request.query_params.get("tenant")
    if not tenant:
        return Response({"error": "tenant_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    client = Client.objects.filter(tenant=tenant, id=client_id).first()
    if not client:
        return Response({"error": "Client not found"}, status=status.HTTP_404_NOT_FOUND)

    client.delete()
    return Response({"message": "Client deleted successfully"}, status=status.HTTP_204_NO_CONTENT)





class MeasureUnitListCreateView(generics.ListCreateAPIView):
    """List all measure units or create a new measure unit."""
    serializer_class = serializers.MeasureUnitSerializer
    permission_classes = [permissions.IsAuthenticated, permissions.IsAdminUser]
    
    def get_queryset(self):
        """Ensure MeasureUnit is queried from public schema."""
        with schema_context(get_public_schema_name()):
            return MeasureUnit.objects.all()
    
    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        if self.request.method == "GET":
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]
    
    def create(self, request, *args, **kwargs):
        """Create measure unit in public schema."""
        with schema_context(get_public_schema_name()):
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)


class MeasureUnitDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a measure unit."""
    serializer_class = serializers.MeasureUnitSerializer
    permission_classes = [permissions.IsAuthenticated, permissions.IsAdminUser]
    
    def get_queryset(self):
        """Ensure MeasureUnit is queried from public schema."""
        with schema_context(get_public_schema_name()):
            return MeasureUnit.objects.all()
    
    def get_object(self):
        """Get measure unit object from public schema."""
        with schema_context(get_public_schema_name()):
            return super().get_object()
    
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT", "DELETE"}:
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]
    
    def update(self, request, *args, **kwargs):
        """Update measure unit in public schema."""
        with schema_context(get_public_schema_name()):
            partial = kwargs.pop('partial', False)
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data)
    
    def destroy(self, request, *args, **kwargs):
        """Soft delete by setting is_active=False."""
        with schema_context(get_public_schema_name()):
            instance = self.get_object()
            abbreviation = instance.abbreviation
            instance.is_active = False
            instance.save()
            return Response(
                {
                    "message": f"Measure unit {abbreviation} (ID: {instance.id}) has been removed (deactivated).",
                    "id": instance.id,
                    "abbreviation": abbreviation,
                    "is_active": False
                },
                status=status.HTTP_200_OK
            )






class TenantBySubdomainView(generics.RetrieveAPIView):
    """Retrieve tenant by subdomain. Allows any user in that tenant."""
    serializer_class = serializers.TenantBySubdomainSerializer
    authentication_classes = [TenantAwareJWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'subdomain'
    lookup_url_kwarg = 'subdomain'

    def get_queryset(self):
        with schema_context(get_public_schema_name()):
            return Tenant.objects.all()

    def get_object(self):
        subdomain = self.kwargs.get('subdomain')
        with schema_context(get_public_schema_name()):
            try:
                return Tenant.objects.get(subdomain=subdomain)
            except Tenant.DoesNotExist:
                from rest_framework.exceptions import NotFound
                raise NotFound("Tenant with this subdomain does not exist.")