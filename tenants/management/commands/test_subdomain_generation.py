from django.core.management.base import BaseCommand
from django.conf import settings
from tenants.subdomain_manager import subdomain_manager

class Command(BaseCommand):
    help = 'Test subdomain generation without database access'
    
    def add_arguments(self, parser):
        parser.add_argument('--name', type=str, required=True, help='Company name to generate subdomain from')
        parser.add_argument('--subdomain', type=str, help='Specific subdomain to test')
    
    def handle(self, *args, **options):
        name = options['name']
        subdomain = options.get('subdomain')
        
        self.stdout.write(f'Testing subdomain generation for: {name}')
        
        # Generate subdomain
        if not subdomain:
            generated_subdomain = subdomain_manager.generate_subdomain_from_name(name)
            self.stdout.write(f'Generated subdomain: {generated_subdomain}')
        else:
            generated_subdomain = subdomain
        
        # Test format validation (without database check)
        if subdomain_manager._is_valid_format(generated_subdomain):
            self.stdout.write(self.style.SUCCESS(f'✓ Subdomain format is valid: {generated_subdomain}'))
        else:
            self.stdout.write(self.style.ERROR(f'✗ Subdomain format is invalid: {generated_subdomain}'))
        
        # Show what the full domain would be
        base_domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
        full_domain = f"{generated_subdomain}.{base_domain}"
        self.stdout.write(f'Full domain would be: {full_domain}')