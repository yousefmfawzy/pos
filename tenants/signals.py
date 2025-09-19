from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from .models import Tenant, Domain
import logging

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Tenant)
def create_tenant_domain(sender, instance, created, **kwargs):
    """
    Automatically create a domain for a new tenant.
    """
    if created:
        base_domain = getattr(settings, 'BASE_DOMAIN', 'detalls-sa.com')
        domain_name = f"{instance.subdomain}.{base_domain}"
        
        # Check if domain already exists
        if not Domain.objects.filter(domain=domain_name).exists():
            try:
                domain = Domain.objects.create(
                    domain=domain_name,
                    tenant=instance,
                    is_primary=True
                )
                logger.info(f'Created domain {domain_name} for tenant {instance.arabic_name}')
            except Exception as e:
                logger.error(f'Failed to create domain {domain_name} for tenant {instance.arabic_name}: {e}')
        else:
            logger.warning(f'Domain {domain_name} already exists for tenant {instance.arabic_name}')
