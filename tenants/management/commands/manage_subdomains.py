from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from tenants.models import Tenant, Domain
from tenants.subdomain_manager import subdomain_manager
import json

class Command(BaseCommand):
    help = 'Manage subdomains for tenants'
    
    def add_arguments(self, parser):
        parser.add_argument(
            'action',
            choices=['create', 'delete', 'validate', 'list', 'fix-all'],
            help='Action to perform'
        )
        parser.add_argument(
            '--tenant-id',
            type=int,
            help='Specific tenant ID to operate on'
        )
        parser.add_argument(
            '--subdomain',
            type=str,
            help='Specific subdomain to use or validate'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force operation even if subdomain exists'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes'
        )
    
    def handle(self, *args, **options):
        action = options['action']
        tenant_id = options.get('tenant_id')
        subdomain = options.get('subdomain')
        force = options.get('force', False)
        dry_run = options.get('dry_run', False)
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
        
        if action == 'create':
            self.create_subdomains(tenant_id, subdomain, force, dry_run)
        elif action == 'delete':
            self.delete_subdomains(tenant_id, force, dry_run)
        elif action == 'validate':
            self.validate_subdomain(subdomain)
        elif action == 'list':
            self.list_subdomains()
        elif action == 'fix-all':
            self.fix_all_subdomains(force, dry_run)
    
    def create_subdomains(self, tenant_id, subdomain, force, dry_run):
        """Create subdomains for tenants"""
        if tenant_id:
            tenants = Tenant.objects.filter(id=tenant_id)
        else:
            tenants = Tenant.objects.filter(subdomain__isnull=True) | Tenant.objects.filter(subdomain='')
        
        if not tenants.exists():
            self.stdout.write(self.style.WARNING('No tenants found to process'))
            return
        
        created_count = 0
        error_count = 0
        
        for tenant in tenants:
            self.stdout.write(f'Processing tenant: {tenant.arabic_name} (ID: {tenant.id})')
            
            if not dry_run:
                result = subdomain_manager.create_subdomain_for_tenant(tenant, subdomain)
                
                if result['success']:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'✓ Created subdomain: {result["subdomain"]}.{settings.BASE_DOMAIN}'
                        )
                    )
                    if result['dns_created']:
                        self.stdout.write('  ✓ DNS record created')
                    else:
                        self.stdout.write(self.style.WARNING('  ⚠ DNS record creation failed'))
                    created_count += 1
                else:
                    self.stdout.write(
                        self.style.ERROR(f'✗ Failed: {"; ".join(result["errors"])}')
                    )
                    error_count += 1
            else:
                # Dry run - just show what would happen
                if not tenant.subdomain:
                    suggested = subdomain_manager.generate_subdomain_from_name(tenant.arabic_name)
                    validation = subdomain_manager.validate_subdomain(suggested)
                    if validation['is_available']:
                        self.stdout.write(f'  Would create: {suggested}.{settings.BASE_DOMAIN}')
                    else:
                        self.stdout.write(f'  Would try alternatives for: {suggested}')
        
        if not dry_run:
            self.stdout.write(
                self.style.SUCCESS(f'\nSummary: {created_count} created, {error_count} errors')
            )
    
    def delete_subdomains(self, tenant_id, force, dry_run):
        """Delete subdomains for tenants"""
        if not tenant_id:
            raise CommandError('--tenant-id is required for delete action')
        
        try:
            tenant = Tenant.objects.get(id=tenant_id)
        except Tenant.DoesNotExist:
            raise CommandError(f'Tenant with ID {tenant_id} not found')
        
        if not tenant.subdomain:
            self.stdout.write(self.style.WARNING('Tenant has no subdomain to delete'))
            return
        
        if not dry_run:
            result = subdomain_manager.delete_subdomain_for_tenant(tenant)
            
            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Deleted subdomain for tenant {tenant.arabic_name}')
                )
                if result['dns_deleted']:
                    self.stdout.write('  ✓ DNS record deleted')
            else:
                self.stdout.write(
                    self.style.ERROR(f'✗ Failed: {"; ".join(result["errors"])}')
                )
        else:
            self.stdout.write(f'Would delete subdomain: {tenant.subdomain}.{settings.BASE_DOMAIN}')
    
    def validate_subdomain(self, subdomain):
        """Validate a subdomain"""
        if not subdomain:
            raise CommandError('--subdomain is required for validate action')
        
        result = subdomain_manager.validate_subdomain(subdomain)
        
        if result['is_valid']:
            self.stdout.write(self.style.SUCCESS(f'✓ Subdomain "{subdomain}" is valid'))
        else:
            self.stdout.write(self.style.ERROR(f'✗ Subdomain "{subdomain}" is invalid'))
            for error in result['errors']:
                self.stdout.write(f'  - {error}')
        
        if result['is_available']:
            self.stdout.write(self.style.SUCCESS(f'✓ Subdomain "{subdomain}" is available'))
        else:
            self.stdout.write(self.style.WARNING(f'⚠ Subdomain "{subdomain}" is not available'))
            if result['suggestions']:
                self.stdout.write('Suggestions:')
                for suggestion in result['suggestions'][:5]:
                    self.stdout.write(f'  - {suggestion}')
    
    def list_subdomains(self):
        """List all subdomains"""
        tenants = Tenant.objects.filter(subdomain__isnull=False).exclude(subdomain='')
        
        if not tenants.exists():
            self.stdout.write('No tenants with subdomains found')
            return
        
        self.stdout.write(f'Found {tenants.count()} tenants with subdomains:\n')
        
        for tenant in tenants:
            domain_name = f"{tenant.subdomain}.{settings.BASE_DOMAIN}"
            domain_exists = Domain.objects.filter(domain=domain_name).exists()
            
            status = '✓' if domain_exists else '✗'
            self.stdout.write(
                f'{status} {tenant.arabic_name} -> {domain_name} (ID: {tenant.id})'
            )
    
    def fix_all_subdomains(self, force, dry_run):
        """Fix all subdomain issues"""
        self.stdout.write('Fixing all subdomain issues...')
        
        # Find tenants without subdomains
        tenants_without_subdomains = Tenant.objects.filter(
            subdomain__isnull=True
        ) | Tenant.objects.filter(subdomain='')
        
        if tenants_without_subdomains.exists():
            self.stdout.write(f'Found {tenants_without_subdomains.count()} tenants without subdomains')
            self.create_subdomains(None, None, force, dry_run)
        
        # Find domains without DNS records
        domains_without_dns = []
        for tenant in Tenant.objects.filter(subdomain__isnull=False).exclude(subdomain=''):
            domain_name = f"{tenant.subdomain}.{settings.BASE_DOMAIN}"
            if not Domain.objects.filter(domain=domain_name).exists():
                domains_without_dns.append(tenant)
        
        if domains_without_dns:
            self.stdout.write(f'Found {len(domains_without_dns)} tenants with missing domain records')
            for tenant in domains_without_dns:
                if not dry_run:
                    domain_name = f"{tenant.subdomain}.{settings.BASE_DOMAIN}"
                    Domain.objects.create(
                        domain=domain_name,
                        tenant=tenant,
                        is_primary=True
                    )
                    self.stdout.write(f'✓ Created domain record for {tenant.arabic_name}')
                else:
                    self.stdout.write(f'Would create domain record for {tenant.arabic_name}')