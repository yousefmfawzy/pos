from django.core.management.base import BaseCommand
from django.test import RequestFactory
from tenants.middleware import DebugTenantMiddleware
from tenants.models import Tenant, Domain
from django_tenants.utils import get_tenant_model
import logging

# Set up logging to see debug messages
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('tenants.middleware')

class Command(BaseCommand):
    help = 'Comprehensive debug of tenant middleware and database'
    
    def handle(self, *args, **options):
        self.stdout.write('Comprehensive Tenant Debug')
        self.stdout.write('=' * 50)
        
        # 1. Check what's in the database
        self.stdout.write('\n1. Database Contents:')
        self.stdout.write('-' * 30)
        
        try:
            # List all tenants
            tenants = Tenant.objects.all()
            self.stdout.write(f'Total tenants: {tenants.count()}')
            for tenant in tenants:
                self.stdout.write(f'  - {tenant.arabic_name} (subdomain: {tenant.subdomain}, schema: {tenant.schema_name})')
            
            # List all domains
            domains = Domain.objects.all()
            self.stdout.write(f'\nTotal domains: {domains.count()}')
            for domain in domains:
                self.stdout.write(f'  - {domain.domain} -> {domain.tenant.arabic_name}')
                
        except Exception as e:
            self.stdout.write(f'✗ Error checking database: {e}')
            import traceback
            traceback.print_exc()
        
        # 2. Test specific domain lookup
        self.stdout.write('\n2. Testing Domain Lookup:')
        self.stdout.write('-' * 30)
        
        test_domain = 'company.detalls-sa.com'
        try:
            domain = Domain.objects.get(domain=test_domain)
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Schema: {domain.tenant.schema_name}')
        except Domain.DoesNotExist:
            self.stdout.write(f'✗ Domain not found: {test_domain}')
            # Try to find similar domains
            similar_domains = Domain.objects.filter(domain__icontains='company')
            if similar_domains.exists():
                self.stdout.write('Similar domains found:')
                for d in similar_domains:
                    self.stdout.write(f'  - {d.domain}')
        except Exception as e:
            self.stdout.write(f'✗ Error looking up domain: {e}')
        
        # 3. Test middleware with debug logging
        self.stdout.write('\n3. Testing Middleware with Debug Logging:')
        self.stdout.write('-' * 30)
        
        try:
            factory = RequestFactory()
            request = factory.get('/', HTTP_HOST=test_domain)
            
            self.stdout.write(f'Request HTTP_HOST: {request.META.get("HTTP_HOST")}')
            
            # Create middleware
            middleware = DebugTenantMiddleware(lambda r: None)
            
            # This should trigger debug logging
            middleware.process_request(request)
            
            if hasattr(request, 'tenant'):
                self.stdout.write(f'✓ Tenant found in request: {request.tenant.arabic_name}')
            else:
                self.stdout.write('✗ No tenant found in request')
                
        except Exception as e:
            self.stdout.write(f'✗ Error testing middleware: {e}')
            import traceback
            traceback.print_exc()
        
        # 4. Test with different hostname formats
        self.stdout.write('\n4. Testing Different Hostname Formats:')
        self.stdout.write('-' * 30)
        
        test_hostnames = [
            'company.detalls-sa.com',
            'company.detalls-sa.com:443',
            'company.detalls-sa.com:80',
        ]
        
        for hostname in test_hostnames:
            try:
                factory = RequestFactory()
                request = factory.get('/', HTTP_HOST=hostname)
                
                middleware = DebugTenantMiddleware(lambda r: None)
                middleware.process_request(request)
                
                if hasattr(request, 'tenant'):
                    self.stdout.write(f'✓ {hostname} -> {request.tenant.arabic_name}')
                else:
                    self.stdout.write(f'✗ {hostname} -> No tenant')
                    
            except Exception as e:
                self.stdout.write(f'✗ {hostname} -> Error: {e}')
