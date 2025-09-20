from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import logging
from django.utils import timezone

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
