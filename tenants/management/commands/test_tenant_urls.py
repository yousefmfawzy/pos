from django.core.management.base import BaseCommand
from django.test import Client
from django.test.utils import override_settings
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('tenants.middleware')

class Command(BaseCommand):
    help = 'Test tenant URL resolution'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing Tenant URL Resolution')
        self.stdout.write('=' * 50)
        
        # Test different URLs
        test_urls = [
            '/',
            '/api/health/',
            '/api/tenant-debug/',
        ]
        
        for url in test_urls:
            self.stdout.write(f'\nTesting URL: {url}')
            self.stdout.write('-' * 30)
            
            try:
                # Create a test client with the tenant hostname
                client = Client(HTTP_HOST='company.detalls-sa.com')
                response = client.get(url)
                
                self.stdout.write(f'Status Code: {response.status_code}')
                
                if response.status_code == 200:
                    self.stdout.write('✓ Request successful')
                    # Show first 200 characters of response
                    content = response.content.decode()[:200]
                    self.stdout.write(f'Response: {content}...')
                else:
                    self.stdout.write(f'✗ Request failed')
                    content = response.content.decode()[:200]
                    self.stdout.write(f'Error: {content}...')
                    
            except Exception as e:
                self.stdout.write(f'✗ Error: {e}')
                import traceback
                traceback.print_exc()
