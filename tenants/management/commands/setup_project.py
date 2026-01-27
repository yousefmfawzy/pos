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

    def column_exists(self, table_name, column_name, schema='public'):
        """Check if a column exists in a table."""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.columns 
                    WHERE table_schema = %s 
                    AND table_name = %s 
                    AND column_name = %s
                );
            """, [schema, table_name, column_name])
            return cursor.fetchone()[0]

    def ensure_currency_table(self):
        """Ensure the Currency table exists, create it if missing."""
        if not self.table_exists('tenants_currency', 'public'):
            self.stdout.write(self.style.WARNING('⚠ Currency table does not exist. Creating it...'))
            try:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        CREATE TABLE tenants_currency (
                            id BIGSERIAL PRIMARY KEY,
                            code VARCHAR(10) UNIQUE NOT NULL,
                            name VARCHAR(100) NOT NULL,
                            symbol VARCHAR(10) NOT NULL,
                            is_active BOOLEAN DEFAULT TRUE NOT NULL
                        );
                    """)
                self.stdout.write(self.style.SUCCESS('  ✓ Created tenants_currency table'))
                return True
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'  ✗ Failed to create Currency table: {e}'))
                return False
        return True

    def ensure_currency_id_column(self):
        """Ensure the currency_id column exists in tenants_tenant table, create it if missing."""
        if not self.table_exists('tenants_tenant', 'public'):
            self.stdout.write(self.style.WARNING('⚠ tenants_tenant table does not exist.'))
            return False

        if not self.column_exists('tenants_tenant', 'currency_id', 'public'):
            self.stdout.write(self.style.WARNING('⚠ currency_id column does not exist. Creating it...'))
            try:
                with connection.cursor() as cursor:
                    # Add the column
                    cursor.execute("""
                        ALTER TABLE tenants_tenant 
                        ADD COLUMN currency_id BIGINT NULL;
                    """)
                    
                    # Add foreign key constraint if currency table exists
                    if self.table_exists('tenants_currency', 'public'):
                        try:
                            cursor.execute("""
                                ALTER TABLE tenants_tenant 
                                ADD CONSTRAINT tenants_tenant_currency_id_fkey 
                                FOREIGN KEY (currency_id) 
                                REFERENCES tenants_currency(id) 
                                ON DELETE SET DEFAULT;
                            """)
                        except Exception as fk_error:
                            # Constraint might already exist or table might not be ready
                            self.stdout.write(self.style.WARNING(f'  ⚠ Could not add foreign key constraint: {fk_error}'))
                    
                    # Create index for better performance
                    try:
                        cursor.execute("""
                            CREATE INDEX IF NOT EXISTS tenants_tenant_currency_id_idx 
                            ON tenants_tenant(currency_id);
                        """)
                    except Exception:
                        pass  # Index might already exist
                    
                self.stdout.write(self.style.SUCCESS('  ✓ Created currency_id column'))
                return True
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'  ✗ Failed to create currency_id column: {e}'))
                return False
        return True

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

        # Step 4: Ensure database schema is correct
        self.stdout.write(self.style.SUCCESS('\n🔧 Verifying database schema...'))
        with schema_context('public'):
            # Ensure Currency table exists
            if not self.ensure_currency_table():
                self.stdout.write(self.style.ERROR('✗ Failed to create Currency table. Aborting.'))
                return
            
            # Ensure currency_id column exists in Tenant table
            if not self.ensure_currency_id_column():
                self.stdout.write(self.style.ERROR('✗ Failed to create currency_id column. Aborting.'))
                return

        # Step 5: Ensure default currencies exist
        self.stdout.write(self.style.SUCCESS('\n💰 Setting up default currencies...'))
        with schema_context('public'):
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

        # Step 6: Set up public tenant
        if not options['skip_public_tenant']:
            self.stdout.write(self.style.SUCCESS('\n🏢 Setting up public tenant...'))
            with schema_context('public'):
                # Ensure currency_id column exists before querying Tenant
                if not self.ensure_currency_id_column():
                    self.stdout.write(self.style.ERROR('✗ currency_id column is missing. Cannot create public tenant.'))
                    return
                
                # Get USD currency
                try:
                    usd_currency = Currency.objects.get(code='USD')
                except Currency.DoesNotExist:
                    self.stdout.write(self.style.ERROR('✗ USD currency not found. Please ensure currencies are set up first.'))
                    return

                # Create or get public tenant
                try:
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
                except ProgrammingError as e:
                    if 'does not exist' in str(e):
                        self.stdout.write(self.style.ERROR(f'✗ Database schema issue: {e}'))
                        self.stdout.write(self.style.ERROR('✗ Please ensure migrations are properly applied.'))
                        return
                    else:
                        raise
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'✗ Failed to set up public tenant: {e}'))
                    return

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

        # Step 7: Collect static files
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
        
        # CRITICAL: Close database connection after setup
        try:
            connection.close()
        except Exception:
            pass