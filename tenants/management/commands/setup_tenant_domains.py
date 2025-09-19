from django.core.management.base import BaseCommand
from django.conf import settings
from tenants.models import Tenant, Domain

class Command(BaseCommand):
    help = 'Set up domains for existing tenants'

    def add_arguments(self, parser):
        parser.add_argument('--base-domain', type=str, 
                          default=getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com'),
                          help='Base domain (e.g., detalls-sa.com)')
        parser.add_argument('--tenant-id', type=int, help='Specific tenant ID to update')
        parser.add_argument('--force', action='store_true', 
                          help='Force update existing domains')

    def handle(self, *args, **options):
        base_domain = options['base_domain']
        tenant_id = options.get('tenant_id')
        force = options.get('force', False)
        
        if tenant_id:
            tenants = Tenant.objects.filter(id=tenant_id)
        else:
            tenants = Tenant.objects.all()
        
        created_count = 0
        updated_count = 0
        skipped_count = 0
        
        for tenant in tenants:
            domain_name = f"{tenant.subdomain}.{base_domain}"
            
            # Check if domain already exists
            existing_domain = Domain.objects.filter(domain=domain_name).first()
            
            if not existing_domain:
                try:
                    domain = Domain.objects.create(
                        domain=domain_name,
                        tenant=tenant,
                        is_primary=True
                    )
                    self.stdout.write(
                        self.style.SUCCESS(f'Created domain {domain_name} for tenant {tenant.arabic_name}')
                    )
                    created_count += 1
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Failed to create domain {domain_name} for tenant {tenant.arabic_name}: {e}')
                    )
            elif force:
                # Update existing domain
                existing_domain.tenant = tenant
                existing_domain.is_primary = True
                existing_domain.save()
                self.stdout.write(
                    self.style.WARNING(f'Updated domain {domain_name} for tenant {tenant.arabic_name}')
                )
                updated_count += 1
            else:
                self.stdout.write(
                    self.style.WARNING(f'Domain {domain_name} already exists for tenant {tenant.arabic_name}')
                )
                skipped_count += 1
        
        self.stdout.write(
            self.style.SUCCESS(f'\nSummary: Created {created_count}, Updated {updated_count}, Skipped {skipped_count}')
        )
