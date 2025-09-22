from django.core.management.base import BaseCommand
from django.conf import settings
from tenants.models import Tenant, Domain
from django_tenants.utils import get_tenant_model, get_public_schema_name
from django.db import connection

class Command(BaseCommand):
    help = 'Debug tenant resolution for subdomains'
    
    def add_arguments(self, parser):
        parser.add_argument('--subdomain', type=str, help='Subdomain to test')
    
    def handle(self, *args, **options):
        subdomain = options.get('subdomain', 'company')
        
        self.stdout.write(f'Debugging tenant resolution for: {subdomain}')
        self.stdout.write('=' * 50)
        
        # Check if tenant exists
        try:
            tenant = Tenant.objects.get(subdomain=subdomain)
            self.stdout.write(f'✓ Tenant found: {tenant.arabic_name} (ID: {tenant.id})')
            self.stdout.write(f'  Schema: {tenant.schema_name}')
            self.stdout.write(f'  Subdomain: {tenant.subdomain}')
            self.stdout.write(f'  Is Active: {tenant.is_active}')
        except Tenant.DoesNotExist:
            self.stdout.write(f'✗ Tenant not found for subdomain: {subdomain}')
            return
        
        # Check if domain exists
        domain_name = f"{subdomain}.{settings.BASE_DOMAIN}"
        try:
            domain = Domain.objects.get(domain=domain_name)
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Is Primary: {domain.is_primary}')
        except Domain.DoesNotExist:
            self.stdout.write(f'✗ Domain not found: {domain_name}')
            return
        
        # Test tenant resolution
        self.stdout.write(f'\nTesting tenant resolution:')
        self.stdout.write('=' * 50)
        
        try:
            # This is how django-tenants resolves tenants
            from django_tenants.middleware.main import TenantMainMiddleware
            from django.http import HttpRequest
            
            # Create a mock request
            request = HttpRequest()
            request.META['HTTP_HOST'] = domain_name
            
            # Test the middleware
            middleware = TenantMainMiddleware(lambda r: None)
            
            # Get the tenant from the request
            tenant_from_request = middleware.get_tenant(request)
            
            if tenant_from_request:
                self.stdout.write(f'✓ Tenant resolved from request: {tenant_from_request.arabic_name}')
            else:
                self.stdout.write('✗ Could not resolve tenant from request')
                
        except Exception as e:
            self.stdout.write(f'✗ Error resolving tenant: {e}')
        
        # Test database connection to tenant schema
        self.stdout.write(f'\nTesting database connection to tenant schema:')
        self.stdout.write('=' * 50)
        
        try:
            # Switch to tenant schema
            connection.set_tenant(tenant)
            
            # Test a simple query
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                self.stdout.write(f'✓ Database connection to tenant schema successful: {result}')
            
            # Switch back to public schema
            connection.set_schema_to_public()
            
        except Exception as e:
            self.stdout.write(f'✗ Error connecting to tenant schema: {e}')
        
        # List all domains
        self.stdout.write(f'\nAll domains in database:')
        self.stdout.write('=' * 50)
        for domain in Domain.objects.all():
            self.stdout.write(f'  {domain.domain} -> {domain.tenant.arabic_name} (Active: {domain.tenant.is_active})')
