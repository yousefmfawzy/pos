from django.core.management.base import BaseCommand
from django.test import Client
from django.conf import settings

class Command(BaseCommand):
    help = 'Simple tenant test'
    
    def handle(self, *args, **options):
        self.stdout.write('Testing tenant access...')
        self.stdout.write('=' * 50)
        
        # Test with Django test client
        client = Client(HTTP_HOST='company.detalls-sa.com')
        
        try:
            # Test the root URL
            response = client.get('/')
            self.stdout.write(f'Root URL status: {response.status_code}')
            if response.status_code == 200:
                self.stdout.write('✓ Root URL accessible')
            else:
                self.stdout.write(f'✗ Root URL error: {response.content.decode()[:200]}')
            
            # Test the health endpoint
            response = client.get('/api/health/')
            self.stdout.write(f'Health endpoint status: {response.status_code}')
            if response.status_code == 200:
                self.stdout.write('✓ Health endpoint accessible')
            else:
                self.stdout.write(f'✗ Health endpoint error: {response.content.decode()[:200]}')
                
        except Exception as e:
            self.stdout.write(f'✗ Error: {e}')
