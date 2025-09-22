from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django_tenants.middleware.main import TenantMainMiddleware
from django.http import HttpRequest
from tenants.models import Tenant, Domain

class Command(BaseCommand):
    help = 'Test subdomain access'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing subdomain access...')
        self.stdout.write('=' * 50)
        
        # Test the subdomain directly
        subdomain = 'company'
        domain_name = f"{subdomain}.detalls-sa.com"
        
        # Check if domain exists
        try:
            domain = Domain.objects.get(domain=domain_name)
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Is Primary: {domain.is_primary}')
        except Domain.DoesNotExist:
            self.stdout.write(f'✗ Domain not found: {domain_name}')
            return
        
        # Test tenant
        tenant = domain.tenant
        self.stdout.write(f'✓ Tenant: {tenant.arabic_name}')
        self.stdout.write(f'  Schema: {tenant.schema_name}')
        self.stdout.write(f'  Active: {tenant.is_active}')
        
        # Test database connection to tenant schema
        from django.db import connection
        try:
            connection.set_tenant(tenant)
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                self.stdout.write(f'✓ Database connection successful: {result}')
            connection.set_schema_to_public()
        except Exception as e:
            self.stdout.write(f'✗ Database error: {e}')
        
        self.stdout.write(f'\nSubdomain should be accessible at: https://{domain_name}')
