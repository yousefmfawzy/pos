from django.urls import path, include
from . import views
urlpatterns = [
    path('tenants/', views.TenantListCreateView.as_view(), name='tenant-list-create'),
    path('tenants/<int:pk>/', views.TenantDetailView.as_view(), name='tenant-detail'),
    path('tenants/<str:subdomain>/', views.TenantBySubdomainView.as_view(), name='tenant-by-subdomain'),


    # SaaS admin endpoints (for managing currencies)
    path('currencies/', views.CurrencyListCreateView.as_view(), name='currency-list-create'),
    path('currencies/<int:pk>/', views.CurrencyDetailView.as_view(), name='currency-detail'),
    
    # Tenant-facing endpoint (read-only, accessible from tenant schemas)
    path('tenant-currencies/', views.TenantCurrencyListView.as_view(), name='tenant-currency-list'),
    

    path('measure-units/', views.MeasureUnitListCreateView.as_view(), name='measure-unit-list-create'),
    path('measure-units/<int:pk>/', views.MeasureUnitDetailView.as_view(), name='measure-unit-detail'),
   
    path('addclients/',views.CreateClientFromSaaS.as_view(), name='client_create'),
    path('clients/',views.list_clients, name='client-list'),
    path('clients/<int:client_id>/',views.retrieve_client),
    path('updateclients/<int:client_id>/',views.update_client),
    path('deleteclients/<int:client_id>/',views.delete_client),
    
    path('domains/', views.DominListCreateView.as_view(), name='domain-list-create'),

    

]