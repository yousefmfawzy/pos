from django_tenants.middleware.main import TenantMainMiddleware
from django_tenants.utils import get_tenant_model
from tenants.models import Domain
import logging

logger = logging.getLogger(__name__)

class DebugTenantMiddleware(TenantMainMiddleware):
    """
    Debug version of TenantMainMiddleware to see what's happening
    """
    
    def process_request(self, request):
        logger.info(f"DebugTenantMiddleware: Processing request for {request.META.get('HTTP_HOST')}")
        
        # Get the hostname
        hostname = self.get_hostname_from_request(request)
        logger.info(f"DebugTenantMiddleware: Hostname: {hostname}")
        
        if not hostname:
            logger.warning("DebugTenantMiddleware: No hostname found")
            return
        
        # Try to get the tenant
        try:
            tenant = self.get_tenant(request, hostname)
            logger.info(f"DebugTenantMiddleware: Tenant found: {tenant}")
            
            if tenant:
                request.tenant = tenant
                logger.info(f"DebugTenantMiddleware: Tenant set in request: {tenant.arabic_name}")
            else:
                logger.warning("DebugTenantMiddleware: No tenant found")
                
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error getting tenant: {e}")
            import traceback
            traceback.print_exc()
    
    def get_hostname_from_request(self, request):
        """Extract hostname from request"""
        hostname = request.META.get('HTTP_HOST', '')
        if ':' in hostname:
            hostname = hostname.split(':')[0]
        return hostname
