from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import logging
from django.utils import timezone
from django_tenants.utils import get_tenant_model
from django.db import connection

# Create your views here.

logger = logging.getLogger(__name__)

@csrf_exempt
@require_http_methods(["GET"])
def health_check(request):
    """
    Health check endpoint for DigitalOcean App Platform
    """
    try:
        # Basic health checks
        from django.db import connection
        from django.core.cache import cache
        
        # Check database connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        
        # Check cache (if configured)
        try:
            cache.set('health_check', 'ok', 10)
            cache.get('health_check')
        except Exception:
            pass  # Cache might not be configured
        
        return JsonResponse({
            'status': 'healthy',
            'database': 'connected',
            'timestamp': str(timezone.now())
        })
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JsonResponse({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': str(timezone.now())
        }, status=503)

@csrf_exempt
@require_http_methods(["GET"])
def tenant_debug(request):
    """
    Debug endpoint to check tenant resolution
    """
    try:
        # Get current tenant
        tenant = get_tenant_model().objects.get(schema_name=connection.schema_name)
        
        return JsonResponse({
            'tenant_found': True,
            'tenant_name': tenant.arabic_name,
            'tenant_subdomain': tenant.subdomain,
            'schema_name': connection.schema_name,
            'is_active': tenant.is_active,
            'host': request.META.get('HTTP_HOST', 'unknown')
        })
        
    except Exception as e:
        return JsonResponse({
            'tenant_found': False,
            'error': str(e),
            'schema_name': connection.schema_name,
            'host': request.META.get('HTTP_HOST', 'unknown')
        })
