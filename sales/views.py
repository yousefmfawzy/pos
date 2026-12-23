from django.shortcuts import render
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated 
from .models import Product,Voucher, Returns_of_supplier,Supplier,Order,Receipt,PurchaseOrder,Invoice,SupplierReturn,OrderItem,PurchaseOrderItem
from . import serializers
from tenantusers.permissions import IsSeller,IsSellerOrManager,TenantModulePermission,IsManager
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.response import Response
from rest_framework import status, generics,permissions
from rest_framework.decorators import api_view ,permission_classes
from django.contrib.auth.hashers import check_password
from tenantusers.authentication import TenantJWTAuthentication
from tenants.models import Tenant
from django.db import connection
from django_tenants.utils import schema_context
from rest_framework.views import APIView
from .models import OrderItem, Product, SupplierReturn, CustomerReturn, Order, PaymentMethod
from .serializers import SupplierReturnSerializer
from datetime import date
from decimal import Decimal
import re

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from rest_framework.exceptions import ValidationError




class ProductCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = serializers.ProductSerializer

    def get_queryset(self):
        # Not select_related: joins can change the row order of a list that has no ORDER BY.
        return Product.objects.filter(suspended=False).prefetch_related(
            *serializers.PRODUCT_RELATIONS
        )

    def get_permissions(self):
        if self.request.method in ['GET', 'POST']:
            return [IsAuthenticated(), TenantModulePermission()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save()
    
#--------------------------------------(product details)----------------------------------------
class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = serializers.ProductSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]

    def get_queryset(self):
        return Product.objects.select_related(*serializers.PRODUCT_RELATIONS)

    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

    def get_object(self):

        lookup_value = self.kwargs.get("lookup")
        products = self.get_queryset()

        # Try numeric lookup
        if lookup_value.isdigit():
            # Try ID first
            product = products.filter(id=int(lookup_value)).first()
            if not product:
                # Try barcode if not found by ID
                product = products.filter(barcode=int(lookup_value)).first()
        else:
            # Try name if not numeric
            matches = list(
                products.filter(
                    Q(english_name__iexact=lookup_value) | Q(arabic_name__iexact=lookup_value)
                )[:2]
            )
            if len(matches) > 1:
                raise ValidationError(
                    {"detail": "More than one product has this name. Use the product ID."}
                )
            product = matches[0] if matches else None

        if not product:
            raise generics.Http404("Product not found")

        return product


        
    #----------------------------------------------------------------------------
#-------------------------------order----------------------------------------------------

class orderCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Order.objects.prefetch_related("items")
    serializer_class = serializers.OrderSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

#---------------------------------------------------------------------------------------
class orderDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Order.objects.all()
    serializer_class = serializers.OrderSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

class ReceiptListCreateView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Receipt.objects.all()
    serializer_class = serializers.ReceiptSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(),  TenantModulePermission()]
        return super().get_permissions()
    
class receiptDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Receipt.objects.all()
    serializer_class = serializers.ReceiptSerializer
    permission_classes = [IsAuthenticated,  IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()

class SupplierListCreateView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Supplier.objects.all()
    serializer_class = serializers.SupplierSerializer
    permission_classes = [IsAuthenticated,IsSellerOrManager]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(),IsSellerOrManager()]
        return super().get_permissions()
    
class supplierDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Supplier.objects.all()
    serializer_class = serializers.SupplierSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(),  IsSellerOrManager()]
        return super().get_permissions()



class PurchaseOrderListCreateView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = PurchaseOrder.objects.prefetch_related("items")
    serializer_class = serializers.PurchaseOrderSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()
    
class PurchaseDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = PurchaseOrder.objects.all()
    serializer_class = serializers.PurchaseOrderSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

class InvoiceListCreateView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Invoice.objects.prefetch_related("items")
    serializer_class = serializers.InvoiceSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()

class InvoiceDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Invoice.objects.all()
    serializer_class = serializers.InvoiceSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    
class ReturnCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Returns_of_supplier.objects.all()
    serializer_class = serializers.ReturnSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    
class ReturnDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Returns_of_supplier.objects.all()
    serializer_class = serializers.ReturnSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT","DELETE"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    

class VoucherCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Voucher.objects.all()
    serializer_class = serializers.VoucherSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def perform_create(self, serializer):
        serializer.save()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()

class VoucherDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = Voucher.objects.all()
    serializer_class = serializers.VoucherSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT","DELETE"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    


#-----------------------------------(supplier return)--------------------------------
class SupplierReturnMultipleView(APIView):
    authentication_classes = [TenantJWTAuthentication]
    permission_classes = [IsAuthenticated, IsSellerOrManager]

    def post(self, request):
        returns_data = request.data.get("returns", [])
        if not returns_data:
            return Response(
                {"error": "No return data provided."},
                status=status.HTTP_400_BAD_REQUEST
            )

        results = []

        for item in returns_data:
            serializer = SupplierReturnSerializer(
                data=item, context={"skip_item_validation": True}
            )
            if not serializer.is_valid():
                results.append({
                    "status": "failed",
                    "errors": serializer.errors,
                })
                continue

            data = serializer.validated_data
            order = data["order"]
            product_item = data["product"]
            quantity = data["quantity"]

            with transaction.atomic():
                try:
                    purchase_order_item = PurchaseOrderItem.objects.select_for_update().get(
                        id=product_item.id,
                        purchase_order=order,
                    )
                except PurchaseOrderItem.DoesNotExist:
                    results.append({
                        "order_id": order.id,
                        "product_id": product_item.id,
                        "status": "failed",
                        "error": "Product not found in this purchase order.",
                    })
                    continue

                if quantity > purchase_order_item.quantity:
                    results.append({
                        "order_id": order.id,
                        "product_id": product_item.id,
                        "status": "failed",
                        "error": "Return quantity exceeds purchased quantity.",
                    })
                    continue

                serializer.save()

                # Keep the item at zero: deleting it would cascade to its return records.
                purchase_order_item.quantity -= quantity
                purchase_order_item.save()

                results.append({
                    "order_id": order.id,
                    "product_id": product_item.id,
                    "status": "success",
                    "new_order_quantity": purchase_order_item.quantity,
                })

        return Response({"results": results}, status=status.HTTP_200_OK)



class supplierreturnlist(generics.ListAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = SupplierReturn.objects.all()
    serializer_class = serializers.SupplierReturnSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    
class supplierreturnDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = SupplierReturn.objects.all()
    serializer_class = serializers.SupplierReturnSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT","DELETE"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    

#=================================================================================
class CustomerReturnMultipleView(APIView):
    authentication_classes = [TenantJWTAuthentication]
    permission_classes = [IsAuthenticated, IsSellerOrManager]

    def post(self, request):
        returns_data = request.data.get("returns", [])
        if not returns_data:
            return Response(
                {"error": "No return data provided."},
                status=status.HTTP_400_BAD_REQUEST
            )

        results = []

        for item in returns_data:
            serializer = serializers.CustomerReturnSerializer(
                data=item, context={"skip_item_validation": True}
            )
            if not serializer.is_valid():
                results.append({
                    "status": "failed",
                    "errors": serializer.errors,
                })
                continue

            data = serializer.validated_data
            order = data["order"]
            product = data["product"]
            quantity = data["quantity"]

            with transaction.atomic():
                # Two returns of one order must not calculate its total at the same time.
                order = Order.objects.select_for_update().get(pk=order.pk)
                order_item = serializers.pick_return_line(
                    OrderItem.objects.select_for_update()
                    .filter(order=order, product=product)
                    .order_by("pk"),
                    quantity,
                )
                if order_item is None:
                    results.append({
                        "order_id": order.id,
                        "product_id": product.id,
                        "status": "failed",
                        "error": "Product not found in this order.",
                    })
                    continue

                if quantity > order_item.quantity:
                    results.append({
                        "order_id": order.id,
                        "product_id": product.id,
                        "status": "failed",
                        "error": "Return quantity exceeds ordered quantity.",
                    })
                    continue

                product = Product.objects.select_for_update().get(pk=product.pk)

                serializer.save()

                order_item.quantity -= quantity
                if order_item.quantity == 0:
                    order_item.delete()
                    new_order_quantity = 0
                else:
                    order_item.save()
                    new_order_quantity = order_item.quantity
                order.recalculate_totals()

                Product.objects.filter(pk=product.pk).update(
                    current_stock=F("current_stock") + quantity
                )
                product.refresh_from_db()

                results.append({
                    "order_id": order.id,
                    "product_id": product.id,
                    "status": "success",
                    "new_order_quantity": new_order_quantity,
                    "new_current_stock": product.current_stock,
                    "new_min_stock": product.min_stock,
                })

        return Response({"results": results}, status=status.HTTP_200_OK)

class customerreturnlist(generics.ListAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = CustomerReturn.objects.all()
    serializer_class = serializers.CustomerReturnSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()
    
class customerreturnDetailView(generics.RetrieveUpdateDestroyAPIView):
    authentication_classes = [TenantJWTAuthentication]
    queryset = CustomerReturn.objects.all()
    serializer_class = serializers.CustomerReturnSerializer
    permission_classes = [IsAuthenticated, IsSellerOrManager]
    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT","DELETE"}:
            return [IsAuthenticated(), IsSellerOrManager()]
        return super().get_permissions()




class CurrencyListCreateView(generics.ListCreateAPIView):
    """
    GET: List all payment methods for current tenant
    POST: Create new payment method (Manager only)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = serializers.PaymentMethodSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return PaymentMethod.objects.all().order_by('display_order', 'name')

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), TenantModulePermission()]
        return [IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        try:
            serializer.save()
        except IntegrityError as e:
            # Check if it's a unique constraint violation on code field
            if 'sales_paymentmethod_code_key' in str(e) or 'code' in str(e).lower():
                raise ValidationError({
                    'code': ['A payment method with this code already exists.']
                })
            # Re-raise if it's a different integrity error
            raise

class CurrencyDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET: Get payment method details
    PUT/PATCH: Update payment method (Manager only)
    DELETE: Soft delete payment method by setting is_active=False (Manager only)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = serializers.PaymentMethodSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return PaymentMethod.objects.all()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated(), TenantModulePermission()]
        return [IsAuthenticated(), IsManager()]

    def perform_destroy(self, instance):
        """Soft delete by setting is_active=False"""
        instance.is_active = False
        instance.save()


class CurrencyActiveListView(generics.ListAPIView):
    """
    GET: List only active payment methods (for use in forms/dropdowns)
    """
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = serializers.PaymentMethodSerializer
    permission_classes = [IsAuthenticated, TenantModulePermission]

    def get_queryset(self):
        return PaymentMethod.objects.filter(is_active=True).order_by('display_order', 'name')


def _parse_iso_date(value, field_name):
    """Parse an optional YYYY-MM-DD query parameter string into a date."""
    if value is None or value == "":
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Invalid {field_name} format. Expected YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid {field_name} format. Expected YYYY-MM-DD.") from exc


class SalesSummaryReportView(APIView):
    """Manager-only sales summary, top products, and low-stock report."""

    authentication_classes = [TenantJWTAuthentication]
    permission_classes = [IsAuthenticated, IsManager]

    def get(self, request):
        try:
            date_from = _parse_iso_date(request.query_params.get("date_from"), "date_from")
            date_to = _parse_iso_date(request.query_params.get("date_to"), "date_to")
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if date_from and date_to and date_from > date_to:
            return Response(
                {"error": "date_from cannot be after date_to."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        orders = Order.objects.all()
        order_items = OrderItem.objects.all()
        if date_from is not None:
            orders = orders.filter(date__date__gte=date_from)
            order_items = order_items.filter(order__date__date__gte=date_from)
        if date_to is not None:
            orders = orders.filter(date__date__lte=date_to)
            order_items = order_items.filter(order__date__date__lte=date_to)

        order_summary = orders.aggregate(
            orders_count=Count("id"),
            revenue=Sum("total_amount"),
        )
        revenue = order_summary["revenue"]
        if revenue is None:
            revenue = Decimal("0.00")

        items_summary = order_items.aggregate(items_sold=Sum("quantity"))
        items_sold = items_summary["items_sold"] or 0

        top_products_qs = (
            order_items.values("product_id", "product__english_name")
            .annotate(quantity=Sum("quantity"))
            .order_by("-quantity", "product_id")[:5]
        )
        top_products = [
            {
                "product_id": row["product_id"],
                "english_name": row["product__english_name"],
                "quantity": row["quantity"],
            }
            for row in top_products_qs
        ]

        low_stock_qs = (
            Product.objects.filter(
                Q(suspended=False) | Q(suspended__isnull=True),
                current_stock__lte=F("min_stock"),
            )
            .order_by("current_stock", "id")
            .values("id", "english_name", "current_stock", "min_stock")
        )
        low_stock = [
            {
                "product_id": row["id"],
                "english_name": row["english_name"],
                "current_stock": row["current_stock"],
                "min_stock": row["min_stock"],
            }
            for row in low_stock_qs
        ]

        return Response(
            {
                "date_from": date_from.isoformat() if date_from else None,
                "date_to": date_to.isoformat() if date_to else None,
                "orders_count": order_summary["orders_count"],
                "revenue": f"{revenue:.2f}",
                "items_sold": items_sold,
                "top_products": top_products,
                "low_stock": low_stock,
            },
            status=status.HTTP_200_OK,
        )

        