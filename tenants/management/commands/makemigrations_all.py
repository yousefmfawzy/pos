from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.conf import settings
from django_tenants.utils import schema_context
from django.apps import apps


class Command(BaseCommand):
    help = 'Run makemigrations for all apps (shared and tenant apps)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what migrations would be created without creating them',
        )
        parser.add_argument(
            '--empty',
            action='store_true',
            help='Create empty migrations',
        )
        parser.add_argument(
            '--noinput',
            '--no-input',
            action='store_true',
            help='Do not prompt for input',
        )
        parser.add_argument(
            '--check',
            action='store_true',
            help='Exit with a non-zero status if migrations are needed',
        )

    def handle(self, *args, **options):
        # Get shared and tenant apps from settings
        shared_apps = getattr(settings, 'SHARED_APPS', [])
        tenant_apps = getattr(settings, 'TENANT_APPS', [])
        
        # Extract app names
        shared_app_names = []
        for app in shared_apps:
            if isinstance(app, str):
                # Skip Django built-in apps (they don't need custom migrations)
                if app.startswith('django.contrib') or app == 'django_tenants':
                    continue
                
                # Handle both 'tenants' and 'tenants.apps.TenantsConfig'
                if '.' in app:
                    # For 'tenants.apps.TenantsConfig', extract 'tenants'
                    parts = app.split('.')
                    app_name = parts[0]  # Get the first part (app name)
                else:
                    app_name = app
                shared_app_names.append(app_name)
            else:
                shared_app_names.append(app.name)

        
        tenant_app_names = []
        for app in tenant_apps:
            if isinstance(app, str):
                app_name = app.split('.')[-1] if '.' in app else app
                tenant_app_names.append(app_name)
            else:
                tenant_app_names.append(app.name)
        
        # Filter out django built-in apps and third-party apps that don't need migrations
        django_apps = [
            'admin', 'auth', 'contenttypes', 'sessions', 
            'messages', 'staticfiles', 'django_tenants'
        ]
        shared_app_names = [app for app in shared_app_names if app not in django_apps]
        
        self.stdout.write(self.style.SUCCESS('\n=== Running makemigrations for SHARED_APPS ==='))
        
        # Run makemigrations for shared apps (in public schema context)
        with schema_context('public'):
            for app_name in shared_app_names:
                try:
                    # Check if app exists
                    apps.get_app_config(app_name)
                    self.stdout.write(f'Checking {app_name}...')
                    call_command(
                        'makemigrations',
                        app_name,
                        dry_run=options.get('dry_run', False),
                        empty=options.get('empty', False),
                        no_input=options.get('noinput', False),
                        check=options.get('check', False),
                        verbosity=options.get('verbosity', 1),
                    )
                except LookupError:
                    self.stdout.write(
                        self.style.WARNING(f'App {app_name} not found, skipping...')
                    )
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error creating migrations for {app_name}: {e}')
                    )
        
        self.stdout.write(self.style.SUCCESS('\n=== Running makemigrations for TENANT_APPS ==='))
        
        # Run makemigrations for tenant apps (normal context)
        for app_name in tenant_app_names:
            try:
                apps.get_app_config(app_name)
                self.stdout.write(f'Checking {app_name}...')
                call_command(
                    'makemigrations',
                    app_name,
                    dry_run=options.get('dry_run', False),
                    empty=options.get('empty', False),
                    no_input=options.get('noinput', False),
                    check=options.get('check', False),
                    verbosity=options.get('verbosity', 1),
                )
            except LookupError:
                self.stdout.write(
                    self.style.WARNING(f'App {app_name} not found, skipping...')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error creating migrations for {app_name}: {e}')
                )
        
        self.stdout.write(self.style.SUCCESS('\n=== Done! ==='))