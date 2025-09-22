from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import connection
from tenants.models import Tenant, Domain
from tenants.subdomain_manager import subdomain_manager
import os

class Command(BaseCommand):
    help = 'Create subdomain for existing tenants'
    
    def add_arguments(self, parser):
        parser.add_argument('--tenant-id', type=int, help='Specific tenant ID to create subdomain for')
        parser.add_argument('--subdomain', type=str, help='Specific subdomain to use')
        parser.add_argument('--name', type=str, help='Company name to generate subdomain from')
        parser.add_argument('--list-tenants', action='store_true', help='List all tenants without subdomains')
    
    def handle(self, *args, **options):
        # Check database connection first
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            self.stdout.write(self.style.SUCCESS('✓ Database connection successful'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ Database connection failed: {e}'))
            return
        
        if options['list_tenants']:
            self.list_tenants_without_subdomains()
            return
        
        tenant_id = options.get('tenant-id')
        subdomain = options.get('subdomain')
        name = options.get('name')
        
        if not tenant_id and not name:
            self.stdout.write(self.style.ERROR('Please provide either --tenant-id or --name'))
            return
        
        if tenant_id:
            try:
                tenant = Tenant.objects.get(id=tenant_id)
            except Tenant.DoesNotExist:
                raise CommandError(f'Tenant with ID {tenant_id} not found')
        else:
            # Find tenant by name
            tenants = Tenant.objects.filter(arabic_name__icontains=name)
            if not tenants.exists():
                self.stdout.write(self.style.ERROR(f'No tenant found with name containing: {name}'))
                return
            elif tenants.count() > 1:
                self.stdout.write(self.style.WARNING(f'Multiple tenants found with name containing: {name}'))
                for t in tenants:
                    self.stdout.write(f'  ID: {t.id} - {t.arabic_name} (subdomain: {t.subdomain or "None"})')
                return
            else:
                tenant = tenants.first()
        
        self.stdout.write(f'Processing tenant: {tenant.arabic_name} (ID: {tenant.id})')
        
        if tenant.subdomain:
            self.stdout.write(self.style.WARNING(f'Tenant already has subdomain: {tenant.subdomain}'))
            response = input('Do you want to update it? (y/N): ')
            if response.lower() != 'y':
                return
        
        # Generate subdomain if not provided
        if not subdomain:
            if name:
                subdomain = subdomain_manager.generate_subdomain_from_name(name)
            else:
                subdomain = subdomain_manager.generate_subdomain_from_name(tenant.arabic_name)
        
        self.stdout.write(f'Generated/Using subdomain: {subdomain}')
        
        # Validate subdomain
        validation = subdomain_manager.validate_subdomain(subdomain)
        
        if not validation['is_valid']:
            self.stdout.write(self.style.ERROR(f'Subdomain validation failed:'))
            for error in validation['errors']:
                self.stdout.write(f'  - {error}')
            return
        
        if not validation['is_available']:
            self.stdout.write(self.style.WARNING(f'Subdomain "{subdomain}" is not available'))
            if validation['suggestions']:
                self.stdout.write('Suggestions:')
                for suggestion in validation['suggestions'][:3]:
                    self.stdout.write(f'  - {suggestion}')
                return
        
        # Create subdomain
        result = subdomain_manager.create_subdomain_for_tenant(tenant, subdomain)
        
        if result['success']:
            self.stdout.write(self.style.SUCCESS(f'✓ Subdomain created successfully: {result["subdomain"]}.{settings.BASE_DOMAIN}'))
            if result['dns_created']:
                self.stdout.write('✓ DNS record created')
            else:
                self.stdout.write(self.style.WARNING('⚠ DNS record creation failed (check DNS API credentials)'))
        else:
            self.stdout.write(self.style.ERROR(f'✗ Subdomain creation failed: {"; ".join(result["errors"])}'))
    
    def list_tenants_without_subdomains(self):
        """List all tenants without subdomains"""
        tenants = Tenant.objects.filter(
            subdomain__isnull=True
        ) | Tenant.objects.filter(subdomain='')
        
        if not tenants.exists():
            self.stdout.write('All tenants have subdomains')
            return
        
        self.stdout.write(f'Found {tenants.count()} tenants without subdomains:')
        for tenant in tenants:
            self.stdout.write(f'  ID: {tenant.id} - {tenant.arabic_name}')
