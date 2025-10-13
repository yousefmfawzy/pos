# Run this in Django shell: python manage.py shell
from tenants.models import Tenant, Domain

# Create public tenant
public_tenant = Tenant(
    schema_name='public',
    arabic_name='Public Tenant',
    english_name='Public Tenant',
    Commercial_Record=12345,
    Subscription_Price=0.00,
    subdomain='public',
    on_trial=False,
    is_active=True
)
public_tenant.save()

# Create domain for localhost
localhost_domain = Domain(
    domain='127.0.0.1',
    tenant=public_tenant,
    is_primary=True
)
localhost_domain.save()

# Create domain for your production server
prod_domain = Domain(
    domain='pos-backend-mujwh.ondigitalocean.app',
    tenant=public_tenant,
    is_primary=True
)
prod_domain.save()
