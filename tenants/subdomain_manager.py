import logging
import re
import string
import random
from typing import Optional, Dict, Any
from django.conf import settings
from django.core.exceptions import ValidationError
from .models import Tenant, Domain
from .dns_manager import get_dns_manager

logger = logging.getLogger(__name__)

class SubdomainManager:
    """
    Manages subdomain creation, validation, and DNS setup for tenants.
    """
    
    def __init__(self):
        self.base_domain = getattr(settings, 'FRONTEND_DOMAIN', 'almohasseb.com')
        self.dns_manager = get_dns_manager()
    
    def _is_valid_format(self, subdomain: str) -> bool:
        """
        Check if subdomain format is valid without database access.
        """
        if not subdomain:
            return False
        
        # Check format
        if not re.match(r'^[a-z][a-z0-9-]*[a-z0-9]$', subdomain):
            return False
        
        # Check length
        if len(subdomain) < 3 or len(subdomain) > 63:
            return False
        
        # Check for reserved words
        reserved_words = [
            'www', 'mail', 'ftp', 'admin', 'api', 'app', 'blog', 'shop',
            'store', 'support', 'help', 'docs', 'status', 'dev', 'test',
            'staging', 'prod', 'production', 'demo', 'example', 'sample'
        ]
        
        if subdomain in reserved_words:
            return False
        
        return True
        
    def generate_subdomain_from_name(self, name: str, max_length: int = 20) -> str:
        """
        Generate a valid subdomain from a company name.
        
        Args:
            name: Company name (Arabic or English)
            max_length: Maximum length of the subdomain
            
        Returns:
            A valid subdomain string
        """
        # Remove special characters and convert to lowercase
        subdomain = re.sub(r'[^a-zA-Z0-9\s]', '', name)
        subdomain = subdomain.lower().strip()
        
        # Replace spaces with hyphens
        subdomain = re.sub(r'\s+', '-', subdomain)
        
        # Remove multiple consecutive hyphens
        subdomain = re.sub(r'-+', '-', subdomain)
        
        # Remove leading/trailing hyphens
        subdomain = subdomain.strip('-')
        
        # Ensure it starts with a letter
        if subdomain and subdomain[0].isdigit():
            subdomain = 'c' + subdomain
        
        # Truncate if too long
        if len(subdomain) > max_length:
            subdomain = subdomain[:max_length].rstrip('-')
        
        # Ensure it's not empty
        if not subdomain:
            subdomain = 'company'
        
        return subdomain
    
    def validate_subdomain(self, subdomain: str) -> Dict[str, Any]:
        """
        Validate a subdomain for correctness and availability.
        
        Args:
            subdomain: The subdomain to validate
            
        Returns:
            Dict with validation results
        """
        result = {
            'is_valid': False,
            'is_available': False,
            'errors': [],
            'suggestions': []
        }
        
        # Check format
        if not re.match(r'^[a-z][a-z0-9-]*[a-z0-9]$', subdomain):
            result['errors'].append(
                "Subdomain must be lowercase, start with a letter, "
                "and contain only letters, numbers, and hyphens"
            )
            return result
        
        # Check length
        if len(subdomain) < 3:
            result['errors'].append("Subdomain must be at least 3 characters long")
            return result
        
        if len(subdomain) > 63:
            result['errors'].append("Subdomain must be less than 63 characters")
            return result
        
        # Check for reserved words
        reserved_words = [
            'www', 'mail', 'ftp', 'admin', 'api', 'app', 'blog', 'shop',
            'store', 'support', 'help', 'docs', 'status', 'dev', 'test',
            'staging', 'prod', 'production', 'demo', 'example', 'sample'
        ]
        
        if subdomain in reserved_words:
            result['errors'].append(f"'{subdomain}' is a reserved word")
            result['suggestions'].append(f"Try '{subdomain}-company' or '{subdomain}-app'")
            return result
        
        result['is_valid'] = True
        
        # Check availability
        if not Tenant.objects.filter(subdomain=subdomain).exists():
            result['is_available'] = True
        else:
            result['errors'].append(f"Subdomain '{subdomain}' is already taken")
            result['suggestions'].extend(self._generate_alternatives(subdomain))
        
        return result
    
    def _generate_alternatives(self, subdomain: str, count: int = 5) -> list:
        """
        Generate alternative subdomain suggestions.
        """
        suggestions = []
        
        # Add numbers
        for i in range(1, count + 1):
            suggestions.append(f"{subdomain}{i}")
        
        # Add random suffixes
        for _ in range(count):
            suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=3))
            suggestions.append(f"{subdomain}-{suffix}")
        
        return suggestions[:count]
    
    def create_subdomain_for_tenant(self, tenant: Tenant, subdomain: str = None) -> Dict[str, Any]:
        """
        Create a complete subdomain setup for a tenant.
        
        Args:
            tenant: The tenant instance
            subdomain: Optional custom subdomain, will generate from name if not provided
            
        Returns:
            Dict with creation results
        """
        result = {
            'success': False,
            'subdomain': None,
            'domain': None,
            'dns_created': False,
            'errors': []
        }
        
        try:
            # Generate subdomain if not provided
            if not subdomain:
                subdomain = self.generate_subdomain_from_name(tenant.arabic_name)
            
            # Validate subdomain
            validation = self.validate_subdomain(subdomain)
            if not validation['is_valid']:
                result['errors'].extend(validation['errors'])
                return result
            
            if not validation['is_available']:
                # Try alternatives
                for suggestion in validation['suggestions'][:3]:
                    alt_validation = self.validate_subdomain(suggestion)
                    if alt_validation['is_available']:
                        subdomain = suggestion
                        break
                else:
                    result['errors'].append("No available subdomain found")
                    return result
            
            # Update tenant with subdomain
            tenant.subdomain = subdomain
            tenant.schema_name = subdomain.lower()
            tenant.save()
            
            # Create domain record
            domain_name = f"{subdomain}.{self.base_domain}"
            domain, created = Domain.objects.get_or_create(
                domain=domain_name,
                defaults={
                    'tenant': tenant,
                    'is_primary': True
                }
            )
            
            if not created:
                domain.tenant = tenant
                domain.is_primary = True
                domain.save()
            
            result['subdomain'] = subdomain
            result['domain'] = domain_name
            
            # Create DNS record
            if self.dns_manager:
                try:
                    dns_success = self.dns_manager.create_subdomain_cname(subdomain, domain_type='frontend')
                    result['dns_created'] = dns_success
                    if not dns_success:
                        result['errors'].append("DNS record creation failed")
                except Exception as e:
                    logger.error(f"DNS creation error: {e}")
                    result['errors'].append(f"DNS error: {str(e)}")
            else:
                result['errors'].append("DNS manager not configured")
            
            result['success'] = True
            logger.info(f"Successfully created subdomain {subdomain} for tenant {tenant.arabic_name}")
            
        except Exception as e:
            logger.error(f"Error creating subdomain for tenant {tenant.id}: {e}")
            result['errors'].append(f"Creation error: {str(e)}")
        
        return result
    
    def delete_subdomain_for_tenant(self, tenant: Tenant) -> Dict[str, Any]:
        """
        Delete subdomain and DNS records for a tenant.
        
        Args:
            tenant: The tenant instance
            
        Returns:
            Dict with deletion results
        """
        result = {
            'success': False,
            'dns_deleted': False,
            'errors': []
        }
        
        try:
            # Delete DNS record
            if self.dns_manager and tenant.subdomain:
                try:
                    dns_success = self.dns_manager.delete_subdomain_cname(tenant.subdomain)
                    result['dns_deleted'] = dns_success
                except Exception as e:
                    logger.error(f"DNS deletion error: {e}")
                    result['errors'].append(f"DNS deletion error: {str(e)}")
            
            # Delete domain records
            domain_name = f"{tenant.subdomain}.{self.base_domain}"
            Domain.objects.filter(domain=domain_name).delete()
            
            result['success'] = True
            logger.info(f"Successfully deleted subdomain for tenant {tenant.arabic_name}")
            
        except Exception as e:
            logger.error(f"Error deleting subdomain for tenant {tenant.id}: {e}")
            result['errors'].append(f"Deletion error: {str(e)}")
        
        return result

# Global instance
subdomain_manager = SubdomainManager()
