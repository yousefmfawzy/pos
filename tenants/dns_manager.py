import requests
import os
import logging
from django.conf import settings
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class HostingerDNSManager:
    """Manages DNS records through Hostinger API"""
    
    def __init__(self):
        self.api_key = os.environ.get('HOSTINGER_API_KEY')
        self.base_url = "https://developers.hostinger.com/api/dns/v1"
        self.domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
        self.frontend_domain = getattr(settings, 'FRONTEND_DOMAIN', 'almohasseb.com')
        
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
    
    def create_subdomain_cname(self, subdomain: str, domain_type: str = 'frontend') -> bool:
        """
        Create a CNAME record for the subdomain on either frontend or backend domain
        
        Args:
            subdomain: The subdomain to create
            domain_type: 'frontend' (for Netlify) or 'backend' (for API)
        """
        if not self.api_key:
            logger.warning("HOSTINGER_API_KEY not set, skipping DNS record creation")
            return False
        
        # Choose the right domain and target based on type
        if domain_type == 'frontend':
            target_domain = self.frontend_domain
            target_host = getattr(settings, 'CNAME_TARGET_FRONTEND', 'pocsass.netlify.app')
        else:
            target_domain = self.domain
            target_host = getattr(settings, 'CNAME_TARGET_BACKEND', 'seahorse-app-jeclw.ondigitalocean.app')
            
        try:
            # Get existing DNS records for the target domain
            existing_records = self.get_dns_records_for_domain(target_domain)
            if existing_records is None:
                logger.error(f"Failed to get existing DNS records for {target_domain}")
                return False
            
            # Check if CNAME record already exists
            for record in existing_records:
                if (record.get('type') == 'CNAME' and 
                    record.get('name') == subdomain):
                    logger.info(f"CNAME record for {subdomain} already exists on {target_domain}")
                    return True
            
            # Create new CNAME record following Hostinger API format
            new_record = {
                'name': subdomain,
                'type': 'CNAME',
                'ttl': 300,
                'records': [{'content': target_host}]
            }
            
            # Add new record to existing records
            updated_records = existing_records + [new_record]
            
            # Try different payload formats based on API testing
            payloads_to_try = [
                {
                    'overwrite': False,
                    'zone': updated_records
                },
                updated_records,
                {
                    'overwrite': True,
                    'zone': updated_records
                }
            ]
            
            for i, payload in enumerate(payloads_to_try, 1):
                try:
                    logger.info(f"Trying payload format {i} for {subdomain}.{target_domain}...")
                    response = requests.put(
                        f"{self.base_url}/zones/{target_domain}",
                        headers=self._get_headers(),
                        json=payload
                    )
                    
                    if response.status_code == 200:
                        logger.info(f"Successfully created CNAME record for {subdomain}.{target_domain} pointing to {target_host}")
                        return True
                    else:
                        logger.warning(f"Format {i} failed with status {response.status_code}: {response.text}")
                        
                except Exception as e:
                    logger.warning(f"Format {i} failed with exception: {e}")
                    continue
            
            logger.error(f"All payload formats failed for {subdomain} on {target_domain}")
            return False
            
        except Exception as e:
            logger.error(f"Error creating CNAME record for {subdomain} on {target_domain}: {e}")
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

    def get_dns_records_for_domain(self, domain: str = None) -> Optional[list]:
        """
        Get all DNS records for a specific domain
        """
        if not self.api_key:
            return None
            
        target_domain = domain or self.domain
        
        try:
            response = requests.get(
                f"{self.base_url}/zones/{target_domain}",
                headers=self._get_headers()
            )
            response.raise_for_status()
            
            data = response.json()
            if isinstance(data, list):
                return data
            else:
                return data.get('zone', [])
                
        except Exception as e:
            logger.error(f"Error getting DNS records for {target_domain}: {e}")
            return None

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
