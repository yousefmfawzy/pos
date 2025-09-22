from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django_tenants.middleware.main import TenantMainMiddleware
from django.http import HttpRequest
from tenants.models import Tenant, Domain
from django_tenants.utils import get_tenant_model

class Command(BaseCommand):
    help = 'Debug tenant middleware in detail'
    
    def handle(self, *args, **options):
        self.stdout.write('Debugging tenant middleware...')
        self.stdout.write('=' * 50)
        
        # Test the subdomain
        subdomain = 'company'
        domain_name = f"{subdomain}.detalls-sa.com"
        
        # Check if domain exists
        try:
            domain = Domain.objects.get(domain=domain_name)
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
        except Domain.DoesNotExist:
            self.stdout.write(f'✗ Domain not found: {domain_name}')
            return
        
        # Create a mock request
        factory = RequestFactory()
        request = factory.get('/', HTTP_HOST=domain_name)
        
        self.stdout.write(f'\nRequest details:')
        self.stdout.write(f'  HTTP_HOST: {request.META.get("HTTP_HOST")}')
        self.stdout.write(f'  SERVER_NAME: {request.META.get("SERVER_NAME")}')
        
        # Test the middleware step by step
        self.stdout.write(f'\nTesting middleware step by step:')
        self.stdout.write('=' * 50)
        
        try:
            # Create middleware
            middleware = TenantMainMiddleware(lambda r: None)
            
            # Test the get_tenant method directly
            self.stdout.write('Testing get_tenant method...')
            tenant = middleware.get_tenant(request, domain_name)
            
            if tenant:
                self.stdout.write(f'✓ Tenant found: {tenant.arabic_name}')
                self.stdout.write(f'  Schema: {tenant.schema_name}')
            else:
                self.stdout.write('✗ No tenant found')
                
        except Exception as e:
            self.stdout.write(f'✗ Error in get_tenant: {e}')
            import traceback
            traceback.print_exc()
        
        # Test the process_request method
        self.stdout.write(f'\nTesting process_request method:')
        self.stdout.write('=' * 50)
        
        try:
            middleware = TenantMainMiddleware(lambda r: None)
            middleware.process_request(request)
            
            if hasattr(request, 'tenant'):
                self.stdout.write(f'✓ Tenant set in request: {request.tenant.arabic_name}')
            else:
                self.stdout.write('✗ No tenant set in request')
                
        except Exception as e:
            self.stdout.write(f'✗ Error in process_request: {e}')
            import traceback
            traceback.print_exc()
        
        # Test with a simple HTTP request
        self.stdout.write(f'\nTesting with simple HTTP request:')
        self.stdout.write('=' * 50)
        
        try:
            from django.test import Client
            client = Client(HTTP_HOST=domain_name)
            response = client.get('/')
            self.stdout.write(f'Response status: {response.status_code}')
            if response.status_code == 200:
                self.stdout.write('✓ Request successful')
            else:
                self.stdout.write(f'✗ Request failed: {response.content.decode()[:200]}')
                
        except Exception as e:
            self.stdout.write(f'✗ Error in HTTP request: {e}')
