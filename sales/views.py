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
from django.db import IntegrityError
from django.db.models import Q
from rest_framework.exceptions import ValidationError




class ProductCreateListView(generics.ListCreateAPIView):
    authentication_classes = [TenantJWTAuthentication]
    serializer_class = serializers.ProductSerializer

    def get_queryset(self):
        return Product.objects.filter(suspended=False)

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
        return Product.objects.all()

    def get_permissions(self):
        if self.request.method in {"GET", "PATCH", "PUT"}:
            return [IsAuthenticated(), TenantModulePermission()]
        return super().get_permissions()

    def get_object(self):

        lookup_value = self.kwargs.get("lookup")

        # Try numeric lookup
        if lookup_value.isdigit():
            # Try ID first
            product = Product.objects.filter(id=int(lookup_value)).first()
            if not product:
                # Try barcode if not found by ID
                product = Product.objects.filter(barcode=int(lookup_value)).first()
        else:
            # Try name if not numeric
            matches = list(
                Product.objects.filter(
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
    queryset = Order.objects.all()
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

class Receiptcraetelistview(generics.ListCreateAPIView):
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

class suppliercraetelistview(generics.ListCreateAPIView):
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
    queryset = PurchaseOrder.objects.all()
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
    queryset = Invoice.objects.all()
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
            serializer = SupplierReturnSerializer(data=item)
            if serializer.is_valid():
                data = serializer.validated_data
                order = data['order']
                product_item = data['product']
                quantity = data['quantity']

                # Fetch the purchase order item safely
                purchase_order_item = PurchaseOrderItem.objects.get(
                    id=product_item.id,
                    purchase_order=order
                )

                # Create the return record
                supplier_return = serializer.save()

                # Update order item quantity
                purchase_order_item.quantity -= quantity
                if purchase_order_item.quantity <= 0:
                    purchase_order_item.delete()
                else:
                    purchase_order_item.save()

                

                results.append({
                    "order_id": order.id,
                    "product_id": product_item.id,
                    "status": "success",
                    "new_order_quantity": purchase_order_item.quantity if purchase_order_item.id else 0,
                    
                })

            else:
                results.append({
                    "status": "failed",
                    "errors": serializer.errors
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
class costReturnMultipleProductsView(APIView):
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
            serializer = serializers.CustomerReturnSerializer(data=item)
            if serializer.is_valid():
                data = serializer.validated_data
                order = data["order"]
                product = data["product"]
                quantity = data["quantity"]

                # Get the order item
                try:
                    order_item = OrderItem.objects.get(order=order, product=product)
                except OrderItem.DoesNotExist:
                    results.append({
                        "order_id": order.id,
                        "product_id": product.id,
                        "status": "failed",
                        "error": "Product not found in this order."
                    })
                    continue

                # Check that return quantity doesn’t exceed available quantity
                if quantity > order_item.quantity:
                    results.append({
                        "order_id": order.id,
                        "product_id": product.id,
                        "status": "failed",
                        "error": "Return quantity exceeds ordered quantity."
                    })
                    continue

                # Create return record
                customer_return = serializer.save()  # creates a CustomerReturn

                # Update order item quantity
                order_item.quantity -= quantity
                if order_item.quantity == 0:
                    order_item.delete()  # optionally remove fully returned items
                else:
                    order_item.save()

                # Returned items go back into stock
                product.current_stock += quantity
                product.save()

                results.append({
                    "order_id": order.id,
                    "product_id": product.id,
                    "status": "success",
                    "new_order_quantity": order_item.quantity if order_item.id else 0,
                    "new_min_stock": product.min_stock
                })
            else:
                results.append({
                    "status": "failed",
                    "errors": serializer.errors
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

        