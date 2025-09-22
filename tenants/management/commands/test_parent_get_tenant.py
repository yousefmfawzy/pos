from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django_tenants.middleware.main import TenantMainMiddleware
from tenants.models import Tenant, Domain
import logging

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger('tenants.middleware')

class Command(BaseCommand):
    help = 'Test the parent get_tenant method directly'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing Parent get_tenant Method')
        self.stdout.write('=' * 50)
        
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
        
        # Also test the domain lookup directly
        self.stdout.write('\nTesting Domain Lookup Directly:')
        self.stdout.write('-' * 30)
        
        try:
            domain = Domain.objects.get(domain='company.detalls-sa.com')
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Is Primary: {domain.is_primary}')
        except Exception as e:
            self.stdout.write(f'✗ Domain lookup error: {e}')
