from django.core.management.base import BaseCommand
from django.test import RequestFactory
from tenants.middleware import DebugTenantMiddleware  # Use your debug middleware
from django.http import HttpRequest

class Command(BaseCommand):
    help = 'Test if middleware is working at all'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing if middleware is working...')
        self.stdout.write('=' * 50)
        
        # Create a mock request
        factory = RequestFactory()
        request = factory.get('/', HTTP_HOST='company.detalls-sa.com')
        
        # Test the middleware - use DebugTenantMiddleware
        middleware = DebugTenantMiddleware(lambda r: None)
        
        try:
            # Check if the middleware has the required methods
            self.stdout.write(f'Middleware class: {middleware.__class__}')
            self.stdout.write(f'Has process_request: {hasattr(middleware, "process_request")}')
            self.stdout.write(f'Has get_tenant: {hasattr(middleware, "get_tenant")}')
            
            # Try to call process_request
            middleware.process_request(request)
            
            # Check if tenant was set
            if hasattr(request, 'tenant'):
                self.stdout.write(f'✓ Tenant found: {request.tenant.arabic_name}')
            else:
                self.stdout.write('✗ No tenant found')
                
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
            import traceback
            traceback.print_exc()
