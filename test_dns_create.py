import os
import requests
import json

# Set environment variable directly
os.environ['HOSTINGER_API_KEY'] = 'ZA1XbB6yAtbYNpXo2key688n5KGPe7aZGnvlTpBff7935e87'
os.environ['BASE_DOMAIN'] = 'detalls-sa.com'

def test_create_cname():
    api_key = os.environ.get('HOSTINGER_API_KEY')
    domain = os.environ.get('BASE_DOMAIN')
    subdomain = "testcompany"
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    # First, get existing records
    print("1. Getting existing DNS records...")
    response = requests.get(
        f'https://developers.hostinger.com/api/dns/v1/zones/{domain}',
        headers=headers
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to get records: {response.text}")
        return False
    
    existing_records = response.json()
    print(f"✅ Found {len(existing_records)} existing records")
    
    # Check if record already exists
    for record in existing_records:
        if record.get('name') == subdomain and record.get('type') == 'CNAME':
            print(f"⚠️  CNAME record for {subdomain} already exists")
            return True
    
    # Create new record
    new_record = {
        'name': subdomain,
        'type': 'CNAME',
        'ttl': 300,
        'records': [{'content': 'pos-backend-mujwh.ondigitalocean.app'}]
    }
    
    # Add to existing records
    updated_records = existing_records + [new_record]
    
    # Try different payload formats
    print("2. Testing payload format 1...")
    payload1 = {
        'overwrite': False,
        'zone': updated_records
    }
    
    response = requests.put(
        f'https://developers.hostinger.com/api/dns/v1/zones/{domain}',
        headers=headers,
        json=payload1
    )
    
    print(f"�� Status: {response.status_code}")
    if response.status_code != 200:
        print(f"❌ Error: {response.text}")
        
        # Try format 2 - just the zone array
        print("3. Testing payload format 2...")
        payload2 = updated_records
        
        response = requests.put(
            f'https://developers.hostinger.com/api/dns/v1/zones/{domain}',
            headers=headers,
            json=payload2
        )
        
        print(f"📡 Status: {response.status_code}")
        if response.status_code != 200:
            print(f"❌ Error: {response.text}")
            return False
        else:
            print("✅ Success with format 2!")
            return True
    else:
        print("✅ Success with format 1!")
        return True

if __name__ == "__main__":
    test_create_cname()
