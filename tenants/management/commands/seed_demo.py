from decimal import Decimal
import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django_tenants.utils import get_public_schema_name, schema_context, tenant_context

from sales.models import Product
from tenants.models import Currency, Domain, Tenant
from tenantusers.models import TenantUser

DEMO_SCHEMA = "demo"
DEMO_SUBDOMAIN = "demo"
DEMO_ENGLISH_NAME = "Demo shop"
DEMO_DOMAIN = "demo.localhost"
DEMO_USERNAME = "manager"
DEMO_EMAIL = "manager@demo.localhost"
DEMO_PASSWORD = "demo-only-password"
DEMO_PRODUCT_NAME = "Widget"


class Command(BaseCommand):
    help = "Create an idempotent local demo shop, manager account, and sample product."

    def handle(self, *args, **options):
        if settings.DEBUG is not True:
            raise CommandError("seed_demo requires DEBUG=True.")

        environment = os.environ.get("ENVIRONMENT", "development").lower()
        if environment != "development":
            raise CommandError("seed_demo requires ENVIRONMENT=development.")

        if os.environ.get("HOSTINGER_API_KEY") or os.environ.get("CLOUDFLARE_API_TOKEN"):
            raise CommandError(
                "Refusing to run while HOSTINGER_API_KEY or CLOUDFLARE_API_TOKEN is set."
            )

        public_schema = get_public_schema_name()
        with schema_context(public_schema):
            currency = Currency.objects.filter(is_active=True).first()
            if not currency:
                raise CommandError(
                    "No active currency found. Run: python manage.py setup_project"
                )

            if not Tenant.objects.filter(schema_name=public_schema).exists():
                raise CommandError(
                    "No public tenant found. Run: python manage.py setup_project"
                )

            existing_by_schema = Tenant.objects.filter(schema_name=DEMO_SCHEMA).first()
            existing_by_subdomain = Tenant.objects.filter(subdomain=DEMO_SUBDOMAIN).first()
            if (
                existing_by_schema
                and existing_by_subdomain
                and existing_by_schema.pk != existing_by_subdomain.pk
            ):
                raise CommandError(
                    f"Schema '{DEMO_SCHEMA}' and subdomain '{DEMO_SUBDOMAIN}' belong to different tenants."
                )

            tenant = existing_by_schema or existing_by_subdomain
            if tenant and (
                tenant.schema_name != DEMO_SCHEMA
                or tenant.subdomain != DEMO_SUBDOMAIN
                or tenant.english_name != DEMO_ENGLISH_NAME
            ):
                raise CommandError(
                    f"A different tenant already uses schema '{DEMO_SCHEMA}' or subdomain '{DEMO_SUBDOMAIN}'."
                )

            existing_domain = Domain.objects.filter(domain=DEMO_DOMAIN).first()
            if existing_domain and (tenant is None or existing_domain.tenant_id != tenant.pk):
                raise CommandError(
                    f"Domain '{DEMO_DOMAIN}' already belongs to another tenant."
                )

            if tenant is None:
                tenant = Tenant(
                    schema_name=DEMO_SCHEMA,
                    subdomain=DEMO_SUBDOMAIN,
                    arabic_name=DEMO_ENGLISH_NAME,
                    english_name=DEMO_ENGLISH_NAME,
                    Currency=currency,
                    End_Date=None,
                    on_trial=False,
                    is_active=True,
                    no_users=5,
                )
                tenant.save(verbosity=0)

        with tenant_context(tenant):
            manager = TenantUser.objects.filter(email=DEMO_EMAIL).first()
            if manager is None:
                if TenantUser.objects.filter(username=DEMO_USERNAME).exists():
                    raise CommandError(
                        f"Username '{DEMO_USERNAME}' is already used in schema '{DEMO_SCHEMA}'."
                    )
                manager = TenantUser(
                    email=DEMO_EMAIL,
                    username=DEMO_USERNAME,
                    role="Manager",
                    is_active=True,
                )
                manager.set_password(DEMO_PASSWORD)
                manager.save()
            elif manager.role != "Manager":
                raise CommandError(f"'{DEMO_EMAIL}' exists but is not a Manager.")

            Product.objects.get_or_create(
                english_name=DEMO_PRODUCT_NAME,
                defaults={
                    "arabic_name": DEMO_PRODUCT_NAME,
                    "price": Decimal("10.00"),
                    "current_stock": 3,
                    "min_stock": 0,
                    "unit_size": Decimal("1.00"),
                },
            )

        # Last, so a refused run does not leave the shop reachable.
        with schema_context(public_schema):
            Domain.objects.get_or_create(
                domain=DEMO_DOMAIN,
                defaults={"tenant": tenant, "is_primary": False},
            )

        self.stdout.write(f"Shop address: http://{DEMO_DOMAIN}:8000")
        self.stdout.write(f"Login: {DEMO_EMAIL} / {DEMO_PASSWORD}")
        self.stdout.write("next: python demo/walkthrough.py")
