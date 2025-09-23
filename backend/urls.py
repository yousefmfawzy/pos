from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenBlacklistView,
)
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse

def home_view(request):
    return JsonResponse({"message": "POS API is running", "status": "success"})


urlpatterns = [
    path("admin/", admin.site.urls),

    path('', include('app.urls')),
    path("", home_view, name="home"),
    path('api/', include('custom_auth.urls')),
    path('ten/', include('tenants.urls')),

    

    # Obtain a pair of access and refresh tokens
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    # Use the refresh token to get a new access token
    path(
        "token/refresh/", TokenRefreshView.as_view(), name="token_refresh"
    ),  # url to get new access token by refresh token
    
    
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
