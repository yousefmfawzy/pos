import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["GET"])
def health_check(request):
    """
    Health check endpoint
    """
    try:
        # Check if tenant is available
        if hasattr(request, 'tenant'):
            tenant_info = {
                'tenant_name': request.tenant.arabic_name,
                'tenant_subdomain': request.tenant.subdomain,
                'schema_name': request.tenant.schema_name,
            }
        else:
            tenant_info = {
                'tenant_name': 'No tenant found',
                'tenant_subdomain': 'No tenant found',
                'schema_name': connection.schema_name,
            }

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
            'timestamp': str(timezone.now()),
            'tenant_info': tenant_info,
        })

    except Exception:
        logger.exception("Health check failed")
        return JsonResponse({
            'status': 'unhealthy',
            'database': 'unavailable',
            'timestamp': str(timezone.now()),
        }, status=503)
