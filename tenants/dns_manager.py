import requests
import os
import logging
from django.conf import settings
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class HostingerDNSManager:
    """
    Manages DNS records through Hostinger API
    Based on official documentation: https://developers.hostinger.com
    """
    
    def __init__(self):
        self.api_key = os.environ.get('HOSTINGER_API_KEY')
        self.base_url = "https://developers.hostinger.com/api/dns/v1"
        self.domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
        
    def _get_headers(self) -> Dict[str, str]:
        """Get API headers with authentication"""
        return {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
    
    def get_dns_records(self) -> Optional[list]:
        """
        Get all DNS records for the domain using GET /api/dns/v1/zones/{domain}
        """
        try:
            response = requests.get(
                f"{self.base_url}/zones/{self.domain}",
                headers=self._get_headers()
            )
            response.raise_for_status()
            
            data = response.json()
            # The API returns a list directly
            if isinstance(data, list):
                return data
            else:
                return data.get('zone', [])
            
        except Exception as e:
            logger.error(f"Error getting DNS records: {e}")
            return None
    
    def create_subdomain_cname(self, subdomain: str) -> bool:
        """
        Create a CNAME record for the subdomain using PUT /api/dns/v1/zones/{domain}
        """
        if not self.api_key:
            logger.warning("HOSTINGER_API_KEY not set, skipping DNS record creation")
            return False
            
        try:
            # Get existing DNS records
            existing_records = self.get_dns_records()
            if existing_records is None:
                logger.error("Failed to get existing DNS records")
                return False
            
            # Check if CNAME record already exists
            for record in existing_records:
                if (record.get('type') == 'CNAME' and 
                    record.get('name') == subdomain):
                    logger.info(f"CNAME record for {subdomain} already exists")
                    return True
            
            # Create new CNAME record following Hostinger API format
            new_record = {
                'name': subdomain,
                'type': 'CNAME',
                'ttl': 300,
                'records': [{'content': 'seahorse-app-jeclw.ondigitalocean.app'}]
            }
            
            # Add new record to existing records
            updated_records = existing_records + [new_record]
            
            # Try different payload formats based on API testing
            payloads_to_try = [
                # Format 1: With overwrite parameter
                {
                    'overwrite': False,
                    'zone': updated_records
                },
                # Format 2: Just the zone array
                updated_records,
                # Format 3: With overwrite true
                {
                    'overwrite': True,
                    'zone': updated_records
                }
            ]
            
            for i, payload in enumerate(payloads_to_try, 1):
                try:
                    logger.info(f"Trying payload format {i}...")
                    response = requests.put(
                        f"{self.base_url}/zones/{self.domain}",
                        headers=self._get_headers(),
                        json=payload
                    )
                    
                    if response.status_code == 200:
                        logger.info(f"Successfully created CNAME record for {subdomain}.{self.domain} using format {i}")
                        return True
                    else:
                        logger.warning(f"Format {i} failed with status {response.status_code}: {response.text}")
                        
                except Exception as e:
                    logger.warning(f"Format {i} failed with exception: {e}")
                    continue
            
            logger.error(f"All payload formats failed for {subdomain}")
            return False
            
        except Exception as e:
            logger.error(f"Error creating CNAME record for {subdomain}: {e}")
            return False
    
    def delete_subdomain_cname(self, subdomain: str) -> bool:
        """
        Delete a CNAME record for the subdomain
        """
        if not self.api_key:
            logger.warning("HOSTINGER_API_KEY not set, skipping DNS record deletion")
            return False
            
        try:
            # Get existing DNS records
            existing_records = self.get_dns_records()
            if existing_records is None:
                logger.error("Failed to get existing DNS records")
                return False
            
            # Find and remove the CNAME record
            updated_records = []
            found = False
            
            for record in existing_records:
                if (record.get('type') == 'CNAME' and 
                    record.get('name') == subdomain):
                    found = True
                    logger.info(f"Found CNAME record for {subdomain} to delete")
                else:
                    updated_records.append(record)
            
            if not found:
                logger.warning(f"CNAME record for {subdomain} not found")
                return False
            
            # Update DNS records (remove the record)
            payload = updated_records
            
            response = requests.put(
                f"{self.base_url}/zones/{self.domain}",
                headers=self._get_headers(),
                json=payload
            )
            response.raise_for_status()
            
            logger.info(f"Successfully deleted CNAME record for {subdomain}.{self.domain}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting CNAME record for {subdomain}: {e}")
            return False

# Keep the Cloudflare manager as backup
class CloudflareDNSManager:
    """
    Manages DNS records through Cloudflare API
    """
    
    def __init__(self):
        self.api_token = os.environ.get('CLOUDFLARE_API_TOKEN')
        self.zone_id = os.environ.get('CLOUDFLARE_ZONE_ID')
        self.base_url = "https://api.cloudflare.com/client/v4"
        self.domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
        
    def _get_headers(self) -> Dict[str, str]:
        """Get API headers with authentication"""
        return {
            'Authorization': f'Bearer {self.api_token}',
            'Content-Type': 'application/json'
        }
    
    def create_subdomain_cname(self, subdomain: str) -> bool:
        """
        Create a CNAME record for the subdomain
        """
        if not self.api_token or not self.zone_id:
            logger.warning("CLOUDFLARE_API_TOKEN or CLOUDFLARE_ZONE_ID not set")
            return False
            
        try:
            # Check if record already exists
            response = requests.get(
                f"{self.base_url}/zones/{self.zone_id}/dns_records",
                headers=self._get_headers(),
                params={'name': f"{subdomain}.{self.domain}", 'type': 'CNAME'}
            )
            response.raise_for_status()
            
            data = response.json()
            existing_records = data.get('result', [])
            if existing_records:
                logger.info(f"CNAME record for {subdomain} already exists")
                return True
            
            # Create new CNAME record
            record_data = {
                'type': 'CNAME',
                'name': subdomain,
                'content': 'seahorse-app-jeclw.ondigitalocean.app',
                'ttl': 300,
                'proxied': True  # Enable Cloudflare proxy
            }
            
            response = requests.post(
                f"{self.base_url}/zones/{self.zone_id}/dns_records",
                headers=self._get_headers(),
                json=record_data
            )
            response.raise_for_status()
            
            logger.info(f"Successfully created CNAME record for {subdomain}.{self.domain}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating CNAME record for {subdomain}: {e}")
            return False

# Factory function to get the appropriate DNS manager
def get_dns_manager():
    """
    Return the appropriate DNS manager based on configuration
    """
    if os.environ.get('HOSTINGER_API_KEY'):
        return HostingerDNSManager()
    elif os.environ.get('CLOUDFLARE_API_TOKEN'):
        return CloudflareDNSManager()
    else:
        logger.warning("No DNS API credentials found")
        return None
