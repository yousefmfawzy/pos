from django.core.management.base import BaseCommand
from tenants.models import Tenant, Domain

class Command(BaseCommand):
    help = 'Check tenant and domain data in database'
    
    def handle(self, *args, **options):
        self.stdout.write('Checking Tenant and Domain Data')
        self.stdout.write('=' * 50)
        
        # Check all tenants
        self.stdout.write('\nTenants:')
        self.stdout.write('-' * 20)
        tenants = Tenant.objects.all()
        for tenant in tenants:
            self.stdout.write(f'ID: {tenant.id}')
            self.stdout.write(f'  Arabic Name: {tenant.arabic_name}')
            self.stdout.write(f'  Subdomain: {tenant.subdomain}')
            self.stdout.write(f'  Schema Name: {tenant.schema_name}')
            self.stdout.write(f'  Is Active: {tenant.is_active}')
            self.stdout.write('')
        
        # Check all domains
        self.stdout.write('Domains:')
        self.stdout.write('-' * 20)
        domains = Domain.objects.all()
        for domain in domains:
            self.stdout.write(f'Domain: {domain.domain}')
            self.stdout.write(f'  Tenant: {domain.tenant.arabic_name}')
            self.stdout.write(f'  Is Primary: {domain.is_primary}')
            self.stdout.write('')
        
        # Check specifically for company
        self.stdout.write('Looking for company-related records:')
        self.stdout.write('-' * 40)
        
        # Check by subdomain
        try:
            tenant_by_subdomain = Tenant.objects.get(subdomain='company')
            self.stdout.write(f'✓ Tenant found by subdomain "company": {tenant_by_subdomain.arabic_name}')
        except Tenant.DoesNotExist:
            self.stdout.write('✗ No tenant found with subdomain "company"')
        
        # Check by domain
        try:
            domain_record = Domain.objects.get(domain='company.detalls-sa.com')
            self.stdout.write(f'✓ Domain found: {domain_record.domain} -> {domain_record.tenant.arabic_name}')
        except Domain.DoesNotExist:
            self.stdout.write('✗ No domain found for "company.detalls-sa.com"')
            
            # Check for similar domains
            similar = Domain.objects.filter(domain__icontains='company')
            if similar.exists():
                self.stdout.write('Similar domains found:')
                for d in similar:
                    self.stdout.write(f'  - {d.domain}')
