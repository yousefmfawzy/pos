from django.core.management.base import BaseCommand
from tenants.models import Tenant, Domain

class Command(BaseCommand):
    help = 'Set up domains for existing tenants'

    def add_arguments(self, parser):
        parser.add_argument('--base-domain', type=str, required=True, 
                          help='Base domain (e.g., detalls-sa.com)')
        parser.add_argument('--tenant-id', type=int, help='Specific tenant ID to update')

    def handle(self, *args, **options):
        base_domain = options['base_domain']
        tenant_id = options.get('tenant_id')
        
        if tenant_id:
            tenants = Tenant.objects.filter(id=tenant_id)
        else:
            tenants = Tenant.objects.all()
        
        for tenant in tenants:
            # Create domain for tenant
            domain_name = f"{tenant.subdomain}.{base_domain}"
            
            # Check if domain already exists
            if not Domain.objects.filter(domain=domain_name).exists():
                domain = Domain.objects.create(
                    domain=domain_name,
                    tenant=tenant,
                    is_primary=True
                )
                self.stdout.write(
                    self.style.SUCCESS(f'Created domain {domain_name} for tenant {tenant.arabic_name}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Domain {domain_name} already exists for tenant {tenant.arabic_name}')
                )
