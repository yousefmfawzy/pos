from rest_framework import generics, permissions
from rest_framework.decorators import api_view ,permission_classes

from tenantusers.models import TenantUser
from .models import Tenant, Domain, Client
from . import serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth.hashers import make_password
from rest_framework.permissions import IsAuthenticated,IsAdminUser
from rest_framework import status, generics,permissions
from django_tenants.utils import get_tenant_model, get_public_schema_name, schema_context


class TenantListCreateView(generics.ListCreateAPIView):

    queryset = Tenant.objects.all()
    serializer_class = serializers.TenantSerializer
    permission_classes = [permissions.IsAuthenticated,permissions.IsAdminUser]
    def get_permissions(self):
        """Allow anonymous POST for new client registration."""
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        if self.request.method == "GET":
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]

class TenantDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Tenant.objects.all()
    serializer_class = serializers.TenantSerializer
    permission_classes = [permissions.IsAuthenticated,permissions.IsAdminUser] 
    
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "DELETE","PUT"}:
            return [permissions.IsAuthenticated(), permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]



class DominListCreateView(generics.ListCreateAPIView):
    """List domains or create a new one."""

    queryset = Domain.objects.all()
    serializer_class = serializers.DomainSerializer
    permission_classes = [permissions.IsAuthenticated]

class CreateClientFromSaaS(APIView):
    def post(self, request, *args, **kwargs):
        schema_name = request.data.get("schema")
        if not schema_name:
            return Response({"error": "schema is required"}, status=400)

        # 1) Get the tenant from PUBLIC schema
        TenantModel = get_tenant_model()
        try:
            with schema_context(get_public_schema_name()):
                tenant = TenantModel.objects.get(schema_name=schema_name)
        except TenantModel.DoesNotExist:
            return Response({"error": f"schema '{schema_name}' not found"}, status=404)

        # 2) Create the client INSIDE the tenant schema, and set tenant/tenant_id
        try:
            with schema_context(schema_name):
                user = Client.objects.create(
                    tenant_id=tenant.id,           # or tenant=tenant if your FK allows it
                    arabic_name=request.data["arabic_name"],
                    english_name=request.data["english_name"],
                    email=request.data["email"],
                    phone=request.data["phone"],
                )
            return Response({"status": "created", "id": user.id}, status=201)

        except Exception as e:
            return Response({"error": str(e)}, status=500)


@api_view(["GET"])
@permission_classes([IsAdminUser])  # only SaaS admins
def list_Clients(request):
    schema_name = request.query_params.get("schema")

    if not schema_name:
        return Response({"error": "schema is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        # check if tenant exists in public schema
        tenant = Tenant.objects.get(schema_name=schema_name)
    except Tenant.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    try:
        with schema_context(schema_name):

            clients = Client.objects.filter()
            serializer = serializers.ClientSerializer(clients, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    

@api_view(["PUT", "PATCH"])
@permission_classes([IsAdminUser])
def update_Clients(request, user_id):
    schema_name = request.query_params.get("schema")

    if not schema_name:
        return Response({"error": "schema is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        tenant = Tenant.objects.get(schema_name=schema_name)
    except Tenant.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    with schema_context(schema_name):
        try:
            user = Client.objects.get(id=user_id)
        except Client.DoesNotExist:
            return Response({"error": "client not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = serializers.ClientSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    
@api_view(["DELETE"])
@permission_classes([IsAdminUser])
def delete_Client(request, user_id):
    schema_name = request.query_params.get("schema")

    if not schema_name:
        return Response({"error": "schema is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        tenant = Tenant.objects.get(schema_name=schema_name)
    except Tenant.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    with schema_context(schema_name):
        try:
            user = Client.objects.get(id=user_id)
        except Client.DoesNotExist:
            return Response({"error": "client not found"}, status=status.HTTP_404_NOT_FOUND)

        user.delete()
        return Response({"message": "client deleted successfully"}, status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def retrive_one_client(request, user_id):
    schema_name = request.query_params.get("schema")

    if not schema_name:
        return Response({"error": "schema is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        tenant = Tenant.objects.get(schema_name=schema_name)
    except Tenant.DoesNotExist:
        return Response({"error": "Tenant not found"}, status=status.HTTP_404_NOT_FOUND)

    with schema_context(schema_name):
        try:
            user = Client.objects.get(id=user_id)
        except Client.DoesNotExist:
            return Response({"error": "client not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = serializers.ClientSerializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)




