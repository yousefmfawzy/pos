import os
import requests
from dotenv import load_dotenv

load_dotenv()

def test_hostinger_api():
    api_key = os.environ.get('HOSTINGER_API_KEY')
    domain = 'posback.shop'
    
    if not api_key:
        print("❌ HOSTINGER_API_KEY not found in environment")
        return
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    
    try:
        # Test getting DNS records
        response = requests.get(
            f'https://developers.hostinger.com/api/dns/v1/zones/{domain}',
            headers=headers
        )
        
        if response.status_code == 200:
            print("✅ Hostinger API connection successful!")
            data = response.json()
            print(f"📋 Found {len(data)} DNS records")
            print(f"📄 Response: {data}")
            return True
        else:
            print(f"❌ API Error: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return False

if __name__ == "__main__":
    test_hostinger_api()
