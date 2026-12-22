# from django.shortcuts import render
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated, SAFE_METHODS
from .models import Customer,InvoiceItem,Invoice,Returns_of_customer
from . import serializers
from tenantusers.permissions import IsSeller,TenantModulePermission
# from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.response import Response
from rest_framework import status, generics,permissions
from tenantusers.authentication import TenantJWTAuthentication
from rest_framework import viewsets
# from sales.serializers import OrderSerializer,OrderItemSerializer
from sales.models import Order
from sales.serializers import PRODUCT_RELATIONS
from rest_framework.decorators import action
from decimal import Decimal



def _recalculate_order_totals(order):
    """Recalculate order subtotal and total_amount from remaining items after a return."""
    order.refresh_from_db()
    subtotal = sum(
        item.quantity * item.product.price
        for item in order.items.select_related("product").all()
    )
    order.subtotal = subtotal
    order.total_amount = subtotal - (order.discount or Decimal("0"))
    order.save()


class customerCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Customer.objects.all()
    serializer_class = serializers.customerSerializers
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

class customerDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Customer.objects.all()
    serializer_class = serializers.customerSerializers
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()



INVOICE_RELATIONS = [f"items__product__{name}" for name in PRODUCT_RELATIONS]


class InvoiceCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Invoice.objects.prefetch_related(*INVOICE_RELATIONS)
    serializer_class = serializers.InvoiceSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()
    
class InvoiceDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Invoice.objects.all()
    serializer_class = serializers.InvoiceSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.method in SAFE_METHODS:
            queryset = queryset.prefetch_related(*INVOICE_RELATIONS)
        return queryset

    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT","DELETE"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()
    


class ReturnCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    # Not select_related: joins can change the row order of a list that has no ORDER BY.
    queryset = Returns_of_customer.objects.prefetch_related("order_item")
    serializer_class = serializers.ReturnSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        data = request.data
        if isinstance(data, dict) and "items" in data and "order_id" in data:
            return self._create_bulk(request)
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        ret = serializer.save()
        order = ret.order
        if order and not order.items.exists():
            order.delete()
        elif order:
            _recalculate_order_totals(order)

    def _create_bulk(self, request):
        order_id = request.data.get("order_id")
        items = request.data.get("items", [])
        if not items:
            return Response(
                {"items": ["This list may not be empty."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            order = Order.objects.get(pk=order_id)
        except Order.DoesNotExist:
            return Response(
                {"order_id": "Order not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        created = []
        errors = []
        for idx, item in enumerate(items):
            payload = {
                "order_id": order_id,
                "product_id": item.get("product_id"),
                "quantity": item.get("quantity"),
                "return_reason": item.get("return_reason", ""),
            }
            ser = serializers.ReturnSerializer(data=payload)
            if ser.is_valid():
                ret = ser.save()
                created.append(serializers.ReturnSerializer(ret).data)
            else:
                errors.append({"index": idx, "errors": ser.errors})
        if errors:
            return Response(
                {"detail": "Some items failed.", "created": created, "errors": errors},
                status=status.HTTP_207_MULTI_STATUS,
            )
        order.refresh_from_db()
        if not order.items.exists():
            order.delete()
        else:
            _recalculate_order_totals(order)
        return Response(created, status=status.HTTP_201_CREATED)




class ReturnDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Returns_of_customer.objects.all()
    serializer_class = serializers.ReturnSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT","DELETE"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()


