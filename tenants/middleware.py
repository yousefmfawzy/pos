from django_tenants.middleware.main import TenantMainMiddleware
from django_tenants.utils import get_tenant_model
from django.conf import settings
from django.apps import apps
from tenants.models import Domain
import logging

logger = logging.getLogger(__name__)

class DebugTenantMiddleware(TenantMainMiddleware):
    """
    Debug version of TenantMainMiddleware to see what's happening
    """
    
    def __init__(self, get_response):
        super().__init__(get_response)
        # Get the domain model using the correct method
        self.domain_model = apps.get_model(settings.TENANT_DOMAIN_MODEL)
        logger.info(f"DebugTenantMiddleware: Domain model set to {self.domain_model}")
    
    def process_request(self, request):
        """
        Override process_request to add comprehensive debug logging
        """
        logger.info(f"DebugTenantMiddleware: Processing request for {request.META.get('HTTP_HOST')}")
        
        # Get the hostname
        hostname = self.get_hostname_from_request(request)
        logger.info(f"DebugTenantMiddleware: Hostname: {hostname}")
        
        if not hostname:
            logger.warning("DebugTenantMiddleware: No hostname found")
            return
        
        # Try to get the tenant manually first
        try:
            logger.info("DebugTenantMiddleware: Attempting manual tenant lookup...")
            tenant = self.get_tenant(request, hostname)
            logger.info(f"DebugTenantMiddleware: Manual lookup result: {tenant}")
            
            if tenant:
                logger.info(f"DebugTenantMiddleware: Tenant found: {tenant.arabic_name}")
            else:
                logger.warning("DebugTenantMiddleware: No tenant found")
                
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error getting tenant: {e}")
            import traceback
            traceback.print_exc()
        
        # Now call the parent's process_request method
        logger.info("DebugTenantMiddleware: Calling parent process_request...")
        try:
            result = super().process_request(request)
            logger.info(f"DebugTenantMiddleware: Parent process_request returned: {result}")
            
            # Check if tenant was set after parent call
            if hasattr(request, 'tenant'):
                logger.info(f"DebugTenantMiddleware: Tenant set after parent call: {request.tenant.arabic_name}")
            else:
                logger.warning("DebugTenantMiddleware: No tenant set after parent call")
                
            return result
            
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error in parent process_request: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_tenant(self, request, hostname):
        """
        Override get_tenant to add debug logging while preserving functionality
        """
        logger.info(f"DebugTenantMiddleware: get_tenant called with hostname: {hostname}")
        
        try:
            # Use the domain model from __init__
            logger.info(f"DebugTenantMiddleware: Using domain model: {self.domain_model}")
            
            # Try to get the domain directly
            try:
                domain = self.domain_model.objects.select_related('tenant').get(domain=hostname)
                logger.info(f"DebugTenantMiddleware: Domain found: {domain.domain}")
                logger.info(f"DebugTenantMiddleware: Domain tenant: {domain.tenant.arabic_name}")
                
                # Set the tenant on the request
                request.tenant = domain.tenant
                logger.info(f"DebugTenantMiddleware: Tenant set on request: {domain.tenant.arabic_name}")
                
                return domain.tenant
                
            except self.domain_model.DoesNotExist:
                logger.warning(f"DebugTenantMiddleware: Domain not found: {hostname}")
                return None
                
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error in get_tenant: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_hostname_from_request(self, request):
        """Extract hostname from request"""
        hostname = request.META.get('HTTP_HOST', '')
        if ':' in hostname:
            hostname = hostname.split(':')[0]
        logger.info(f"DebugTenantMiddleware: Extracted hostname: {hostname}")
        return hostname
