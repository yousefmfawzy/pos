from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django_tenants.middleware.main import TenantMainMiddleware
from tenants.models import Tenant, Domain
from django.conf import settings
from django.apps import apps
import logging

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger('tenants.middleware')

class Command(BaseCommand):
    help = 'Test the parent get_tenant method in detail'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing Parent get_tenant Method in Detail')
        self.stdout.write('=' * 60)
        
        # Create a mock request
        factory = RequestFactory()
        request = factory.get('/', HTTP_HOST='company.detalls-sa.com')
        
        # Create the parent middleware
        middleware = TenantMainMiddleware(lambda r: None)
        
        try:
            # Test get_hostname_from_request
            hostname = middleware.get_hostname_from_request(request)
            self.stdout.write(f'Hostname extracted: {hostname}')
            
            # Test get_tenant directly
            self.stdout.write('Calling get_tenant directly...')
            tenant = middleware.get_tenant(request, hostname)
            
            if tenant:
                self.stdout.write(f'✓ Tenant found: {tenant.arabic_name}')
                self.stdout.write(f'  Schema: {tenant.schema_name}')
                self.stdout.write(f'  Subdomain: {tenant.subdomain}')
            else:
                self.stdout.write('✗ No tenant found')
                
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
            import traceback
            traceback.print_exc()
        
        # Test the domain lookup directly
        self.stdout.write('\nTesting Domain Lookup Directly:')
        self.stdout.write('-' * 30)
        
        try:
            domain_model = apps.get_model(settings.TENANT_DOMAIN_MODEL)
            domain = domain_model.objects.get(domain='company.detalls-sa.com')
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Is Primary: {domain.is_primary}')
        except Exception as e:
            self.stdout.write(f'✗ Domain lookup error: {e}')
        
        # Test the parent middleware's process_request
        self.stdout.write('\nTesting Parent process_request:')
        self.stdout.write('-' * 30)
        
        try:
            factory = RequestFactory()
            request = factory.get('/', HTTP_HOST='company.detalls-sa.com')
            
            middleware = TenantMainMiddleware(lambda r: None)
            result = middleware.process_request(request)
            
            self.stdout.write(f'Parent process_request result: {result}')
            
            if hasattr(request, 'tenant'):
                self.stdout.write(f'✓ Tenant set: {request.tenant.arabic_name}')
            else:
                self.stdout.write('✗ No tenant set')
                
        except Exception as e:
            self.stdout.write(f'✗ Error in process_request: {e}')
            import traceback
            traceback.print_exc()
