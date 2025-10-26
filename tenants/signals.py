from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from django.conf import settings
from django.db import transaction
from .models import Tenant, Domain
from .dns_manager import get_dns_manager
import logging

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Tenant)
def create_tenant_domain_and_dns(sender, instance, created, **kwargs):
    """
    Automatically create a domain and DNS record for a new tenant.
    """
    if created:
        logger.info(f'Signal triggered for tenant creation: {instance.arabic_name} (subdomain: {instance.subdomain})')
        
        # Use FRONTEND_DOMAIN for tenant subdomains instead of BASE_DOMAIN
        frontend_domain = getattr(settings, 'FRONTEND_DOMAIN', 'almohasseb.com')
        domain_name = f"{instance.subdomain}.{frontend_domain}"
        
        # Create Django domain record
        try:
            with transaction.atomic():
                if not Domain.objects.filter(domain=domain_name).exists():
                    domain = Domain.objects.create(
                        domain=domain_name,
                        tenant=instance,
                        is_primary=True
                    )
                    logger.info(f'Successfully created domain {domain_name} for tenant {instance.arabic_name}')
                else:
                    logger.warning(f'Domain {domain_name} already exists for tenant {instance.arabic_name}')
        except Exception as e:
            logger.error(f'Failed to create domain {domain_name} for tenant {instance.arabic_name}: {e}')
            import traceback
            traceback.print_exc()
        
        # Create DNS record - use 'frontend' type to point to Netlify
        dns_manager = get_dns_manager()
        if dns_manager:
            try:
                success = dns_manager.create_subdomain_cname(instance.subdomain, domain_type='frontend')
                if success:
                    logger.info(f'Successfully created DNS record for {instance.subdomain}.{frontend_domain}')
                else:
                    logger.error(f'Failed to create DNS record for {instance.subdomain}.{frontend_domain}')
            except Exception as e:
                logger.error(f'Error creating DNS record: {e}')
                import traceback
                traceback.print_exc()
        else:
            logger.warning('No DNS manager configured, skipping DNS record creation')

@receiver(pre_delete, sender=Tenant)
def delete_tenant_dns(sender, instance, **kwargs):
    """
    Delete DNS record when tenant is deleted.
    """
    dns_manager = get_dns_manager()
    if dns_manager:
        try:
            success = dns_manager.delete_subdomain_cname(instance.subdomain)
            if success:
                logger.info(f'Successfully deleted DNS record for {instance.subdomain}')
            else:
                logger.warning(f'Failed to delete DNS record for {instance.subdomain}')
        except Exception as e:
            logger.error(f'Error deleting DNS record: {e}')
