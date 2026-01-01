from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse

def tenant_home(request):
    """Home view for tenant subdomains"""
    return JsonResponse({
        "message": f"Welcome to {request.tenant.arabic_name if hasattr(request, 'tenant') else 'Unknown'} tenant",
        "tenant": request.tenant.arabic_name if hasattr(request, 'tenant') else 'Unknown',
        "subdomain": request.tenant.subdomain if hasattr(request, 'tenant') else 'Unknown',
        "status": "success"
    })

urlpatterns = [
    path("", tenant_home, name="tenant_home"),  # Add root path
    path("admin/", admin.site.urls),
    path('', include('app.urls')),
    path("tenuser/", include("tenantusers.urls")), 
    path('seller/', include('sales.urls')),
    path('customer/', include('customer.urls')),
    path('manager/', include('manager.urls')),  # Add this line
]
