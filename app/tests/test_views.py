from django.test import TestCase, Client
from django.core.cache import cache
from django_tenants.utils import get_tenant_model
from unittest.mock import patch, MagicMock
import json


class HealthCheckViewTest(TestCase):
    """Test cases for the health_check endpoint"""
    
    def setUp(self):
        """Set up test client"""
        self.client = Client()
        self.health_url = '/api/health/'
    
    def test_health_check_success_without_tenant(self):
        """Test health check when no tenant is present"""
        response = self.client.get(self.health_url)
        
        # Assert response status
        self.assertEqual(response.status_code, 200)
        
        # Parse JSON response
        data = json.loads(response.content)
        
        # Assert response structure
        self.assertEqual(data['status'], 'healthy')
        self.assertEqual(data['database'], 'connected')
        self.assertIn('timestamp', data)
        self.assertIn('tenant_info', data)
        
        # Assert tenant_info when no tenant
        tenant_info = data['tenant_info']
        self.assertEqual(tenant_info['tenant_name'], 'No tenant found')
        self.assertEqual(tenant_info['tenant_subdomain'], 'No tenant found')
        self.assertIn('schema_name', tenant_info)
    
    def test_health_check_success_with_tenant(self):
        """Test health check when tenant is present on request"""
        # Create a mock tenant
        Tenant = get_tenant_model()
        tenant = Tenant.objects.create(
            schema_name='test_schema',
            arabic_name='Test Tenant',
            subdomain='test',
            is_active=True
        )
        
        # Simulate request with tenant attribute
        request = MagicMock()
        request.tenant = tenant
        request.method = 'GET'
        
        # Use the view directly to test with tenant
        from app.views import health_check
        response = health_check(request)
        
        # Parse JSON response
        data = json.loads(response.content)
        
        # Assert response structure
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data['status'], 'healthy')
        self.assertEqual(data['database'], 'connected')
        self.assertIn('timestamp', data)
        
        # Assert tenant_info when tenant exists
        tenant_info = data['tenant_info']
        self.assertEqual(tenant_info['tenant_name'], 'Test Tenant')
        self.assertEqual(tenant_info['tenant_subdomain'], 'test')
        self.assertEqual(tenant_info['schema_name'], 'test_schema')
    
    def test_health_check_database_connection(self):
        """Test that health check verifies database connection"""
        response = self.client.get(self.health_url)
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        
        # Database should be connected
        self.assertEqual(data['database'], 'connected')
    
    def test_health_check_cache_handling(self):
        """Test that health check handles cache gracefully"""
        # Clear cache first
        cache.clear()
        
        response = self.client.get(self.health_url)
        
        # Should succeed even if cache fails
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data['status'], 'healthy')
    
    @patch('app.views.connection')
    def test_health_check_database_failure(self, mock_connection):
        """Test health check when database connection fails"""
        # Mock database connection failure
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Database connection failed")
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor
        
        response = self.client.get(self.health_url)
        
        # Should return 503 status
        self.assertEqual(response.status_code, 503)
        
        # Parse JSON response
        data = json.loads(response.content)
        self.assertEqual(data['status'], 'unhealthy')
        self.assertEqual(data['database'], 'unavailable')
        self.assertNotIn('error', data)
        self.assertIn('timestamp', data)
    
    def test_health_check_only_get_method(self):
        """Test that health check only accepts GET requests"""
        # Test POST request
        response = self.client.post(self.health_url)
        self.assertEqual(response.status_code, 405)  # Method not allowed
        
        # Test PUT request
        response = self.client.put(self.health_url)
        self.assertEqual(response.status_code, 405)
        
        # Test DELETE request
        response = self.client.delete(self.health_url)
        self.assertEqual(response.status_code, 405)
    
    def test_health_check_response_format(self):
        """Test that health check returns proper JSON format"""
        response = self.client.get(self.health_url)
        
        # Check content type
        self.assertEqual(response['Content-Type'], 'application/json')
        
        # Check that response is valid JSON
        data = json.loads(response.content)
        self.assertIsInstance(data, dict)

    def test_tenant_debug_endpoint_returns_404(self):
        """Test that the removed tenant-debug endpoint returns 404"""
        response = self.client.get('/api/tenant-debug/')
        self.assertEqual(response.status_code, 404)