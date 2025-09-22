from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django_tenants.middleware.main import TenantMainMiddleware
from django.http import HttpRequest

class Command(BaseCommand):
    help = 'Test tenant middleware simple'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing tenant middleware...')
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
                self.stdout.write(f'  Schema: {request.tenant.schema_name}')
            else:
                self.stdout.write('✗ No tenant found in request')
                
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
            import traceback
            traceback.print_exc()
