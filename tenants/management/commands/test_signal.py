from django.core.management.base import BaseCommand
from tenants.models import Tenant, Domain
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Test if signals are working'

    def handle(self, *args, **options):
        # Check existing tenants
        tenants = Tenant.objects.all()
        self.stdout.write(f"Found {tenants.count()} tenants")
        
        for tenant in tenants:
            base_domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
            domain_name = f"{tenant.subdomain}.{base_domain}"
            
            domain_exists = Domain.objects.filter(domain=domain_name).exists()
            self.stdout.write(f"Tenant: {tenant.arabic_name} (subdomain: {tenant.subdomain})")
            self.stdout.write(f"  Expected domain: {domain_name}")
            self.stdout.write(f"  Domain exists: {domain_exists}")
            
            if not domain_exists:
                # Create the missing domain
                try:
                    domain = Domain.objects.create(
                        domain=domain_name,
                        tenant=tenant,
                        is_primary=True
                    )
                    self.stdout.write(self.style.SUCCESS(f"  ✓ Created missing domain: {domain_name}"))
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"  ✗ Failed to create domain: {e}"))
            else:
                self.stdout.write(self.style.SUCCESS(f"  ✓ Domain already exists"))
