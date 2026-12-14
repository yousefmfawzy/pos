from django.urls import path, include
from . import views
urlpatterns = [
    
    path('products/',views.ProductCreateListView.as_view()),
    path('products/<str:lookup>/',views.ProductDetailView.as_view()),
    
    path('orders/',views.orderCreateListView.as_view()),
    path('orders/<int:pk>/',views.orderDetailView.as_view()),
    
    path('receipts/',views.Receiptcraetelistview.as_view()),
    path('receipts/<int:pk>/',views.receiptDetailView.as_view()),
    
    path('suppliers/',views.suppliercraetelistview.as_view()),
    path('suppliers/<int:pk>/',views.supplierDetailView.as_view()),
    
    path('purchasess/',views.PurchaseOrderListCreateView.as_view()),
    path('purchasess/<int:pk>/',views.PurchaseDetailView.as_view()),
    
    path('supinvoices/',views.InvoiceListCreateView.as_view()),
    path('supinvoices/<int:pk>/',views.InvoiceDetailView.as_view()),
    
    path('returns/',views.ReturnCreateListView.as_view()),
    path('returns/<int:pk>/',views.ReturnDetailView.as_view()),
   
    path('vouchers/',views.VoucherCreateListView.as_view()),
    path('vouchers/<int:pk>/',views.VoucherDetailView.as_view()),
   
    path("supreturns/", views.SupplierReturnMultipleView.as_view(), name="return-multiple-products"),
    path('supplierreturns/',views.supplierreturnlist.as_view()),
    path('supplierreturns/<int:pk>/',views.supplierreturnDetailView.as_view()),
    
    path("costreturns/", views.costReturnMultipleProductsView.as_view(), name="cost-return-multiple-products"),
    path('customerreturns/',views.customerreturnlist.as_view()),
    path('customerreturns/<int:pk>/',views.customerreturnDetailView.as_view()),
   
    # Payment Method endpoints
    path('currency/', views.CurrencyListCreateView.as_view(), name='currency-list-create'),
    path('currency/active/', views.CurrencyActiveListView.as_view(), name='currency-active-list'),
    path('currency/<int:pk>/', views.CurrencyDetailView.as_view(), name='currency-detail'),

    # Reports
    path('reports/summary/', views.SalesSummaryReportView.as_view(), name='sales-summary-report'),
]