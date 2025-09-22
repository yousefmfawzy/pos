from django.core.management.base import BaseCommand
from django_tenants.utils import get_tenant_model, get_domain_model
from tenants.models import Tenant, Domain

class Command(BaseCommand):
    help = 'Test tenant resolution directly'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing tenant resolution directly...')
        self.stdout.write('=' * 50)
        
        # Test the subdomain
        subdomain = 'company'
        domain_name = f"{subdomain}.detalls-sa.com"
        
        # Get models
        tenant_model = get_tenant_model()
        domain_model = get_domain_model()
        
        self.stdout.write(f'Tenant model: {tenant_model}')
        self.stdout.write(f'Domain model: {domain_model}')
        
        # Test domain lookup
        try:
            domain = domain_model.objects.select_related('tenant').get(domain=domain_name)
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Is Primary: {domain.is_primary}')
            
            # Test tenant
            tenant = domain.tenant
            self.stdout.write(f'✓ Tenant: {tenant.arabic_name}')
            self.stdout.write(f'  Schema: {tenant.schema_name}')
            self.stdout.write(f'  Active: {tenant.is_active}')
            
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
            import traceback
            traceback.print_exc()
        
        # Test with Django test client
        self.stdout.write(f'\nTesting with Django test client:')
        self.stdout.write('=' * 50)
        
        try:
            from django.test import Client
            client = Client(HTTP_HOST=domain_name)
            response = client.get('/')
            self.stdout.write(f'Response status: {response.status_code}')
            if response.status_code == 200:
                self.stdout.write('✓ Request successful')
                self.stdout.write(f'Response: {response.content.decode()[:200]}')
            else:
                self.stdout.write(f'✗ Request failed: {response.content.decode()[:200]}')
                
        except Exception as e:
            self.stdout.write(f'✗ Error in HTTP request: {e}')
            import traceback
            traceback.print_exc()
