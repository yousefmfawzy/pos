from django.core.management.base import BaseCommand
from django_tenants.utils import get_domain_model, get_tenant_model
from tenants.models import Domain

class Command(BaseCommand):
    help = 'Test domain model access'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing Domain Model Access')
        self.stdout.write('=' * 50)
        
        try:
            # Test get_domain_model
            domain_model = get_domain_model()
            self.stdout.write(f'Domain model: {domain_model}')
            self.stdout.write(f'Domain model == Domain: {domain_model == Domain}')
            
            # Test get_tenant_model
            tenant_model = get_tenant_model()
            self.stdout.write(f'Tenant model: {tenant_model}')
            
            # Test domain lookup
            domain = domain_model.objects.get(domain='company.detalls-sa.com')
            self.stdout.write(f'✓ Domain found: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
            import traceback
            traceback.print_exc()
