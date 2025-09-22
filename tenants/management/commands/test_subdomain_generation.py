from django.core.management.base import BaseCommand
from django.conf import settings
from tenants.models import Tenant
from tenants.subdomain_manager import subdomain_manager
import json

class Command(BaseCommand):
    help = 'Test subdomain creation for a new tenant'
    
    def add_arguments(self, parser):
        parser.add_argument('--name', type=str, required=True, help='Company name to generate subdomain from')
        parser.add_argument('--subdomain', type=str, help='Specific subdomain to test')
        parser.add_argument('--create-tenant', action='store_true', help='Actually create a test tenant')
    
    def handle(self, *args, **options):
        name = options['name']
        subdomain = options.get('subdomain')
        create_tenant = options.get('create_tenant', False)
        
        self.stdout.write(f'Testing subdomain creation for: {name}')
        
        # Generate subdomain
        if not subdomain:
            generated_subdomain = subdomain_manager.generate_subdomain_from_name(name)
            self.stdout.write(f'Generated subdomain: {generated_subdomain}')
        else:
            generated_subdomain = subdomain
        
        # Validate subdomain
        validation = subdomain_manager.validate_subdomain(generated_subdomain)
        
        self.stdout.write(f'\nValidation Results:')
        self.stdout.write(f'  Valid: {validation["is_valid"]}')
        self.stdout.write(f'  Available: {validation["is_available"]}')
        
        if validation['errors']:
            self.stdout.write(f'  Errors: {", ".join(validation["errors"])}')
        
        if validation['suggestions']:
            self.stdout.write(f'  Suggestions: {", ".join(validation["suggestions"][:3])}')
        
        if create_tenant and validation['is_valid'] and validation['is_available']:
            # Create a test tenant
            tenant = Tenant.objects.create(
                arabic_name=name,
                english_name=f"Test {name}",
                Commercial_Record=12345,
                Subscription_Price=100.00,
                subdomain=generated_subdomain
            )
            
            self.stdout.write(f'\nCreated test tenant: {tenant.arabic_name} (ID: {tenant.id})')
            
            # Test subdomain creation
            result = subdomain_manager.create_subdomain_for_tenant(tenant)
            
            if result['success']:
                self.stdout.write(self.style.SUCCESS(f'✓ Subdomain created successfully: {result["subdomain"]}.{settings.BASE_DOMAIN}'))
                if result['dns_created']:
                    self.stdout.write('✓ DNS record created')
                else:
                    self.stdout.write(self.style.WARNING('⚠ DNS record creation failed'))
            else:
                self.stdout.write(self.style.ERROR(f'✗ Subdomain creation failed: {", ".join(result["errors"])}'))
        else:
            self.stdout.write('\nUse --create-tenant to actually create a test tenant')