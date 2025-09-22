from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django_tenants.middleware.main import TenantMainMiddleware
from django.http import HttpRequest

class Command(BaseCommand):
    help = 'Test middleware simple'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing middleware simple...')
        self.stdout.write('=' * 50)
        
        # Create a mock request
        factory = RequestFactory()
        request = factory.get('/', HTTP_HOST='company.detalls-sa.com')
        
        # Test the middleware
        middleware = TenantMainMiddleware(lambda r: None)
        
        try:
            # Process the request
            response = middleware(request)
            
            # Check if tenant was set
            if hasattr(request, 'tenant'):
                self.stdout.write(f'✓ Tenant found: {request.tenant.arabic_name}')
            else:
                self.stdout.write('✗ No tenant found')
                
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
            import traceback
            traceback.print_exc()
        
        # Test with a real HTTP request
        self.stdout.write(f'\nTesting with real HTTP request:')
        self.stdout.write('=' * 50)
        
        try:
            from django.test import Client
            client = Client(HTTP_HOST='company.detalls-sa.com')
            response = client.get('/')
            self.stdout.write(f'Response status: {response.status_code}')
            if response.status_code == 200:
                self.stdout.write('✓ Request successful')
            else:
                self.stdout.write(f'✗ Request failed: {response.content.decode()[:200]}')
                
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
