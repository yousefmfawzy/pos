from django_tenants.middleware.main import TenantMainMiddleware
from django_tenants.utils import get_tenant_model
from django.conf import settings
from django.apps import apps
from tenants.models import Domain
from django.db import connection
from django.http import Http404
import logging
import traceback


logger = logging.getLogger(__name__)

class DebugTenantMiddleware(TenantMainMiddleware):
    """
    Debug version of TenantMainMiddleware to see what's happening
    """
    
    def __init__(self, get_response):
        super().__init__(get_response)
        # Get the domain model using the correct method
        self.domain_model = apps.get_model(settings.TENANT_DOMAIN_MODEL)
        self.tenant_model = get_tenant_model()
        logger.info(f"DebugTenantMiddleware: Domain model set to {self.domain_model}")
        logger.info(f"DebugTenantMiddleware: Tenant model set to {self.tenant_model}")
    
    def process_request(self, request):
        """
        Completely override process_request to handle tenant resolution ourselves
        """
        logger.info(f"DebugTenantMiddleware: Processing request for {request.META.get('HTTP_HOST')}")
        
        # Get the hostname
        hostname = self.get_hostname_from_request(request)
        logger.info(f"DebugTenantMiddleware: Hostname: {hostname}")
        
        if not hostname:
            logger.warning("DebugTenantMiddleware: No hostname found")
            return
        
        # Try to get the tenant
        try:
            logger.info("DebugTenantMiddleware: Looking up tenant...")
            tenant = self.get_tenant(request, hostname)
            
            if tenant:
                logger.info(f"DebugTenantMiddleware: Tenant found: {tenant.arabic_name}")
                
                # Set the tenant on the request
                request.tenant = tenant
                logger.info(f"DebugTenantMiddleware: Tenant set on request: {tenant.arabic_name}")
                
                # Switch to the tenant's schema
                connection.set_tenant(tenant)
                logger.info(f"DebugTenantMiddleware: Switched to tenant schema: {tenant.schema_name}")
                
                # Check if this is the public tenant - use public URL conf
                if tenant.schema_name == 'public':
                    request.urlconf = settings.PUBLIC_SCHEMA_URLCONF
                    logger.info(f"DebugTenantMiddleware: Public tenant detected, using public URL conf: {settings.PUBLIC_SCHEMA_URLCONF}")
                else:
                    # Set the URL configuration for regular tenants
                    request.urlconf = settings.ROOT_URLCONF
                    logger.info(f"DebugTenantMiddleware: Set URL conf to: {settings.ROOT_URLCONF}")
                
            else:
                logger.warning("DebugTenantMiddleware: No tenant found")
                # If no tenant found and we should show public, set public URL conf
                if getattr(settings, 'SHOW_PUBLIC_IF_NO_TENANT_FOUND', False):
                    request.urlconf = settings.PUBLIC_SCHEMA_URLCONF
                    logger.info(f"DebugTenantMiddleware: Set URL conf to public: {settings.PUBLIC_SCHEMA_URLCONF}")
                else:
                    logger.warning("DebugTenantMiddleware: No tenant found and SHOW_PUBLIC_IF_NO_TENANT_FOUND is False")
                    raise Http404("No tenant found")
                
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error in process_request: {e}")
            traceback.print_exc()
            try:
                connection.close()
            except Exception:
                pass
            # Instead of raising 404, fall back to public schema for SaaS endpoints
            if getattr(settings, 'SHOW_PUBLIC_IF_NO_TENANT_FOUND', False):
                request.urlconf = settings.PUBLIC_SCHEMA_URLCONF
                logger.info(f"DebugTenantMiddleware: Error occurred, falling back to public URL conf: {settings.PUBLIC_SCHEMA_URLCONF}")
                return  # Don't raise exception, let request proceed
            raise Http404("Error resolving tenant")
    
    def get_tenant(self, request, hostname):
        """
        Get tenant by hostname
        """
        logger.info(f"DebugTenantMiddleware: get_tenant called with hostname: {hostname}")
        
        try:
            # Try to get the domain directly
            try:
                # Don't use select_related to avoid Currency_id column issue
                domain = self.domain_model.objects.get(domain=hostname)
                logger.info(f"DebugTenantMiddleware: Domain found: {domain.domain}")
                
                # Try to access tenant, but catch database errors
                try:
                    tenant = domain.tenant
                    logger.info(f"DebugTenantMiddleware: Domain tenant: {tenant.arabic_name}")
                    return tenant
                except Exception as db_error:
                    # Database schema issue (like Currency_id column)
                    logger.error(f"DebugTenantMiddleware: Database error accessing tenant: {db_error}")
                    # Return None to fall back to public schema
                    return None
                
            except self.domain_model.DoesNotExist:
                logger.warning(f"DebugTenantMiddleware: Domain not found: {hostname}")
                return None
                
        except Exception as e:
            logger.error(f"DebugTenantMiddleware: Error in get_tenant: {e}")
            import traceback
            traceback.print_exc()
            # Return None so middleware can fall back to public schema
            return None
    
    def get_hostname_from_request(self, request):
        """Extract hostname from request"""
        hostname = request.META.get('HTTP_HOST', '')
        if ':' in hostname:
            hostname = hostname.split(':')[0]
        logger.info(f"DebugTenantMiddleware: Extracted hostname: {hostname}")
        return hostname

    def process_response(self, request, response):
        """
        Clean up database connections after request
        """
        try:
            # Close connection if it's in an error state or if CONN_MAX_AGE is 0
            if hasattr(connection, 'connection') and connection.connection:
                # Only close if explicitly configured to do so
                conn_max_age = getattr(settings, 'DATABASE_CONNECTION_MAX_AGE', None)
                if conn_max_age == 0:
                    connection.close()
                elif connection.connection.closed:
                    connection.close()
        except Exception:
            pass
        return response

    
