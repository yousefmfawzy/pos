from django_tenants.middleware.main import TenantMainMiddleware
from django_tenants.utils import get_tenant_model
from tenants.models import Domain
import logging

logger = logging.getLogger(__name__)

class DebugTenantMiddleware(TenantMainMiddleware):
    """
    Debug version of TenantMainMiddleware to see what's happening
    """
    
    def get_tenant(self, request, hostname):
        """
        Override get_tenant to add debug logging while preserving functionality
        """
        logger.info(f"DebugTenantMiddleware: Getting tenant for hostname: {hostname}")
        
        try:
            # Call the parent's get_tenant method
            tenant = super().get_tenant(request, hostname)
            
            if tenant:
                logger.info(f"DebugTenantMiddleware: Tenant found: {tenant.arabic_name}")
            else:
                logger.warning("DebugTenantMiddleware: No tenant found for hostname: {hostname}")
            
            return tenant
            
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error getting tenant: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_hostname_from_request(self, request):
        """Extract hostname from request"""
        hostname = request.META.get('HTTP_HOST', '')
        if ':' in hostname:
            hostname = hostname.split(':')[0]
        return hostname
