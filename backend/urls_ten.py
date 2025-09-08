from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse



urlpatterns = [
    path("admin/", admin.site.urls),

    path('', include('app.urls')),
    path ("tenuser/",include("tenantusers.urls")), 
    path('seller/', include('sales.urls')),
    path('customer/', include('customer.urls')),


]