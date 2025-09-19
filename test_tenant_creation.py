# test_tenant_creation.py
import os
import django
from django.conf import settings

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
os.environ['HOSTINGER_API_KEY'] = 'ZA1XbB6yAtbYNpXo2key688n5KGPe7aZGnvlTpBff7935e87'
os.environ['BASE_DOMAIN'] = 'detalls-sa.com'

django.setup()

from tenants.models import Tenant, Domain
from tenants.dns_manager import get_dns_manager
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_tenant_creation():
    """Test creating a tenant and verify subdomain creation"""
    
    print("🧪 Testing Tenant Creation with Subdomain...")
    
    # Test data
    tenant_data = {
        'arabic_name': 'شركة الاختبار',
        'english_name': 'Test Company',
        'subdomain': 'testcompany123',
        'Commercial_Record': 1234567890,
        'Subscription_Price': 100.00,
        'Currency': 'SAR',
        'on_trial': True,
        'is_active': True,
        'no_users': 5,
        'no_branches': 2
    }
    
    try:
        # Test DNS manager first
        print("1. Testing DNS Manager...")
        dns_manager = get_dns_manager()
        if dns_manager:
            print("✅ DNS Manager initialized successfully")
            
            # Test getting existing records
            records = dns_manager.get_dns_records()
            if records:
                print(f"✅ Successfully retrieved {len(records)} DNS records")
            else:
                print("⚠️  No DNS records found or error occurred")
        else:
            print("❌ DNS Manager not available")
            return False
        
        # Test creating a tenant
        print("\n2. Creating tenant...")
        tenant = Tenant.objects.create(**tenant_data)
        print(f"✅ Tenant created: {tenant.arabic_name} (ID: {tenant.id})")
        print(f"   Subdomain: {tenant.subdomain}")
        print(f"   Schema: {tenant.schema_name}")
        
        # Check if domain was created
        print("\n3. Checking domain creation...")
        domain_name = f"{tenant.subdomain}.{settings.BASE_DOMAIN}"
        domain = Domain.objects.filter(domain=domain_name).first()
        
        if domain:
            print(f"✅ Domain created: {domain.domain}")
            print(f"   Primary: {domain.is_primary}")
            print(f"   Tenant: {domain.tenant.arabic_name}")
        else:
            print(f"❌ Domain not found: {domain_name}")
        
        # Check if DNS record was created
        print("\n4. Checking DNS record creation...")
        records = dns_manager.get_dns_records()
        dns_record_found = False
        
        for record in records:
            if (record.get('name') == tenant.subdomain and 
                record.get('type') == 'CNAME'):
                dns_record_found = True
                print(f"✅ DNS CNAME record found: {tenant.subdomain}")
                print(f"   Content: {record.get('records', [{}])[0].get('content', 'N/A')}")
                break
        
        if not dns_record_found:
            print(f"❌ DNS CNAME record not found for {tenant.subdomain}")
        
        # Test accessing the subdomain
        print(f"\n5. Subdomain URL: https://{domain_name}")
        print("   (This should work once DNS propagates)")
        
        return True
        
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        logger.error(f"Test failed: {e}", exc_info=True)
        return False
    
    finally:
        # Clean up - delete the test tenant
        try:
            if 'tenant' in locals():
                print(f"\n6. Cleaning up test tenant...")
                tenant.delete()
                print("✅ Test tenant deleted")
        except Exception as e:
            print(f"⚠️  Error cleaning up: {e}")

if __name__ == "__main__":
    test_tenant_creation()