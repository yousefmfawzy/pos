from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection
from django_tenants.utils import schema_context
from tenants.models import Tenant, Domain, Currency
from django.db.utils import ProgrammingError
import os


class Command(BaseCommand):
    help = 'Complete project setup: migrations, currencies, public tenant, and domains'

    def add_arguments(self, parser):
        parser.add_argument(
            '--skip-migrations',
            action='store_true',
            help='Skip running migrations',
        )
        parser.add_argument(
            '--skip-static',
            action='store_true',
            help='Skip collecting static files',
        )
        parser.add_argument(
            '--skip-public-tenant',
            action='store_true',
            help='Skip creating public tenant',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force setup even if already initialized',
        )

    def table_exists(self, table_name, schema='public'):
        """Check if a table exists in the database."""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = %s 
                    AND table_name = %s
                );
            """, [schema, table_name])
            return cursor.fetchone()[0]

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n🚀 Starting project setup...\n'))

        # Step 1: Check database connection
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            self.stdout.write(self.style.SUCCESS('✓ Database connection OK'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ Database connection failed: {e}'))
            return

        # Step 2: Run shared migrations
        if not options['skip_migrations']:
            self.stdout.write(self.style.SUCCESS('\n📊 Running shared migrations...'))
            try:
                call_command('migrate_schemas', '--shared', verbosity=1)
                self.stdout.write(self.style.SUCCESS('✓ Shared migrations completed'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'✗ Shared migrations failed: {e}'))
                return

            # Step 3: Run tenant migrations
            self.stdout.write(self.style.SUCCESS('\n📊 Running tenant migrations...'))
            try:
                call_command('migrate_schemas', verbosity=1)
                self.stdout.write(self.style.SUCCESS('✓ Tenant migrations completed'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'✗ Tenant migrations failed: {e}'))
                return
        else:
            self.stdout.write(self.style.WARNING('⚠ Skipping migrations'))

        # Step 4: Ensure default currencies exist
        self.stdout.write(self.style.SUCCESS('\n💰 Setting up default currencies...'))
        with schema_context('public'):
            # Check if the Currency table exists
            if not self.table_exists('tenants_currency', 'public'):
                self.stdout.write(self.style.WARNING('⚠ Currency table does not exist. Attempting to create it...'))
                try:
                    # Try to run migrations again, forcing them if needed
                    call_command('migrate', 'tenants', verbosity=1, interactive=False)
                    # Also try migrate_schemas with --shared again
                    call_command('migrate_schemas', '--shared', verbosity=1)
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'✗ Failed to create Currency table: {e}'))
                    self.stdout.write(self.style.ERROR('✗ Please ensure migrations are properly applied.'))
                    return
            
            default_currencies = [
                {'code': 'USD', 'name': 'US Dollar', 'symbol': '$', 'is_active': True},
                {'code': 'SAR', 'name': 'Saudi Riyal', 'symbol': 'ر.س', 'is_active': True},
                {'code': 'EUR', 'name': 'Euro', 'symbol': '€', 'is_active': True},
                {'code': 'KWD', 'name': 'Kuwaiti Dinar', 'symbol': 'د.ك', 'is_active': True},
                {'code': 'AED', 'name': 'UAE Dirham', 'symbol': 'د.إ', 'is_active': True},
            ]

            try:
                for currency_data in default_currencies:
                    currency, created = Currency.objects.get_or_create(
                        code=currency_data['code'],
                        defaults=currency_data
                    )
                    if created:
                        self.stdout.write(self.style.SUCCESS(f'  ✓ Created currency: {currency.code}'))
                    else:
                        self.stdout.write(self.style.SUCCESS(f'  ✓ Currency exists: {currency.code}'))
            except ProgrammingError as e:
                if 'does not exist' in str(e):
                    self.stdout.write(self.style.ERROR(f'✗ Currency table still does not exist: {e}'))
                    self.stdout.write(self.style.ERROR('✗ Please check your database migrations.'))
                    return
                else:
                    raise
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'✗ Failed to set up currencies: {e}'))
                return

        # Step 5: Set up public tenant
        if not options['skip_public_tenant']:
            self.stdout.write(self.style.SUCCESS('\n🏢 Setting up public tenant...'))
            with schema_context('public'):
                # Get USD currency
                try:
                    usd_currency = Currency.objects.get(code='USD')
                except Currency.DoesNotExist:
                    self.stdout.write(self.style.ERROR('✗ USD currency not found. Please run migrations first.'))
                    return

                # Create or get public tenant
                public_tenant, created = Tenant.objects.get_or_create(
                    schema_name='public',
                    defaults={
                        'arabic_name': 'Public Tenant',
                        'english_name': 'Public Tenant',
                        'Commercial_Record': 12345,
                        'Subscription_Price': 0.00,
                        'Currency': usd_currency,
                        'subdomain': 'public',
                        'on_trial': False,
                        'is_active': True
                    }
                )

                if created:
                    self.stdout.write(self.style.SUCCESS('  ✓ Created public tenant'))
                else:
                    # Update currency if missing
                    if not public_tenant.Currency_id:
                        public_tenant.Currency = usd_currency
                        public_tenant.save()
                        self.stdout.write(self.style.SUCCESS('  ✓ Updated public tenant with USD currency'))
                    else:
                        self.stdout.write(self.style.SUCCESS('  ✓ Public tenant already exists'))

                # Create localhost domains (only in development)
                environment = os.environ.get('ENVIRONMENT', 'development').lower()
                if environment == 'development':
                    domains_to_create = [
                        ('127.0.0.1', True),
                        ('localhost', False),
                    ]

                    for domain_name, is_primary in domains_to_create:
                        domain, domain_created = Domain.objects.get_or_create(
                            domain=domain_name,
                            tenant=public_tenant,
                            defaults={'is_primary': is_primary}
                        )
                        if domain_created:
                            self.stdout.write(self.style.SUCCESS(f'  ✓ Created domain: {domain_name}'))
                        elif domain_name == '127.0.0.1' and not domain.is_primary:
                            domain.is_primary = True
                            domain.save()
                            self.stdout.write(self.style.SUCCESS(f'  ✓ Updated domain: {domain_name}'))
        else:
            self.stdout.write(self.style.WARNING('⚠ Skipping public tenant setup'))

        # Step 6: Collect static files
        if not options['skip_static']:
            self.stdout.write(self.style.SUCCESS('\n📁 Collecting static files...'))
            try:
                call_command('collectstatic', '--noinput', verbosity=1)
                self.stdout.write(self.style.SUCCESS('✓ Static files collected'))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f'⚠ Static files collection warning: {e}'))
        else:
            self.stdout.write(self.style.WARNING('⚠ Skipping static files collection'))

        # Final summary
        self.stdout.write(self.style.SUCCESS('\n' + '='*50))
        self.stdout.write(self.style.SUCCESS('✅ Project setup completed successfully!'))
        self.stdout.write(self.style.SUCCESS('='*50 + '\n'))
        self.stdout.write('Next steps:')
        self.stdout.write('  1. Create a superuser: python manage.py createsuperuser')
        self.stdout.write('  2. Start the server: python manage.py runserver')
        self.stdout.write('')