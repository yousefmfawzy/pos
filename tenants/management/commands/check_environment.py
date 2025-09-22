from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import connection
import os

class Command(BaseCommand):
    help = 'Check environment and database configuration'
    
    def handle(self, *args, **options):
        self.stdout.write('Environment Check:')
        self.stdout.write('=' * 50)
        
        # Check environment variables
        self.stdout.write(f'ENVIRONMENT: {os.environ.get("ENVIRONMENT", "Not set")}')
        self.stdout.write(f'DEBUG: {os.environ.get("DEBUG", "Not set")}')
        self.stdout.write(f'BASE_DOMAIN: {getattr(settings, "BASE_DOMAIN", "Not set")}')
        self.stdout.write(f'ALLOWED_HOSTS: {getattr(settings, "ALLOWED_HOSTS", "Not set")}')
        
        # Check database configuration
        self.stdout.write(f'\nDatabase Configuration:')
        self.stdout.write('=' * 50)
        db_config = settings.DATABASES['default']
        self.stdout.write(f'ENGINE: {db_config.get("ENGINE", "Not set")}')
        self.stdout.write(f'HOST: {db_config.get("HOST", "Not set")}')
        self.stdout.write(f'PORT: {db_config.get("PORT", "Not set")}')
        self.stdout.write(f'NAME: {db_config.get("NAME", "Not set")}')
        
        # Test database connection
        self.stdout.write(f'\nDatabase Connection Test:')
        self.stdout.write('=' * 50)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                self.stdout.write(self.style.SUCCESS('✓ Database connection successful'))
                self.stdout.write(f'Test query result: {result}')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ Database connection failed: {e}'))
        
        # Check DNS configuration
        self.stdout.write(f'\nDNS Configuration:')
        self.stdout.write('=' * 50)
        hostinger_key = os.environ.get('HOSTINGER_API_KEY')
        if hostinger_key:
            self.stdout.write('✓ HOSTINGER_API_KEY is set')
        else:
            self.stdout.write('✗ HOSTINGER_API_KEY is not set')
        
        cloudflare_token = os.environ.get('CLOUDFLARE_API_TOKEN')
        if cloudflare_token:
            self.stdout.write('✓ CLOUDFLARE_API_TOKEN is set')
        else:
            self.stdout.write('✗ CLOUDFLARE_API_TOKEN is not set')

    