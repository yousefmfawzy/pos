from django.urls import path, include
from . import views
urlpatterns = [
    path('tenants/', views.TenantListCreateView.as_view(), name='tenant-list-create'),
    path('tenants/<int:pk>/', views.TenantDetailView.as_view(), name='tenant-detail'),
    path('addclients/',views.CreateClientFromSaaS.as_view(), name='client_create'),
    path('clients/',views.list_Clients, name='client-list'),
    path('clients/<int:user_id>/',views.retrive_one_client),
    path('updateclients/<int:user_id>/',views.update_Clients),
    path('deleteclients/<int:user_id>/',views.delete_Client),
    path('domains/', views.DominListCreateView.as_view(), name='domain-list-create'),

    

]