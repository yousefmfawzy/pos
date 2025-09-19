import os
import requests
import json

# Set environment variable directly
os.environ['HOSTINGER_API_KEY'] = 'ZA1XbB6yAtbYNpXo2key688n5KGPe7aZGnvlTpBff7935e87'
os.environ['BASE_DOMAIN'] = 'detalls-sa.com'

def debug_dns_records():
    api_key = os.environ.get('HOSTINGER_API_KEY')
    domain = os.environ.get('BASE_DOMAIN')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # Get existing records to see the exact format
    response = requests.get(
        f'https://developers.hostinger.com/api/dns/v1/zones/{domain}',
        headers=headers
    )
    
    if response.status_code == 200:
        records = response.json()
        print("Existing CNAME records:")
        for record in records:
            if record.get('type') == 'CNAME':
                print(f"  - Name: {record.get('name')}")
                print(f"    Type: {record.get('type')}")
                print(f"    TTL: {record.get('ttl')}")
                print(f"    Records: {record.get('records')}")
                print()
        
        # Check if there's already a record with the same name
        target_name = "company1"
        for record in records:
            if record.get('name') == target_name:
                print(f"❌ Record with name '{target_name}' already exists!")
                print(f"   Existing record: {record}")
                return
        
        print(f"✅ No existing record with name '{target_name}'")
        
        # Test creating a simple record
        new_record = {
            'name': target_name,
            'type': 'CNAME',
            'ttl': 300,
            'records': [{'content': 'pos-backend-mujwh.ondigitalocean.app.'}]  # Note the trailing dot
        }
        
        print(f"Trying to create: {new_record}")
        
        # Try with the exact format from existing records
        updated_records = records + [new_record]
        
        payload = {
            'overwrite': False,
            'zone': updated_records
        }
        
        response = requests.put(
            f'https://developers.hostinger.com/api/dns/v1/zones/{domain}',
            headers=headers,
            json=payload
        )
        
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text}")
        
    else:
        print(f"Failed to get records: {response.text}")

if __name__ == "__main__":
    debug_dns_records()
