"""Tests for the seed_demo management command. Need PostgreSQL (django-tenants)."""
import io
import os
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TransactionTestCase, override_settings
from django_tenants.utils import get_public_schema_name, schema_context, tenant_context

from sales.models import Product
from tenants.models import Currency, Domain, Tenant
from tenantusers.models import TenantUser

SAFE_DEMO_ENV = {
    "ENVIRONMENT": "development",
    "HOSTINGER_API_KEY": "",
    "CLOUDFLARE_API_TOKEN": "",
}


class SeedDemoCommandTests(TransactionTestCase):
    def setUp(self):
        # Creating and deleting tenants fires signals that call the DNS provider.
        dns = patch("tenants.signals.get_dns_manager", return_value=None)
        dns.start()
        self.addCleanup(dns.stop)

    def setup_public_tenant(self):
        public_schema = get_public_schema_name()
        with schema_context(public_schema):
            currency, _ = Currency.objects.get_or_create(
                code="USD",
                defaults={"name": "US Dollar", "symbol": "$", "is_active": True},
            )
            Tenant.objects.get_or_create(
                schema_name=public_schema,
                defaults={
                    "arabic_name": "Public Tenant",
                    "english_name": "Public Tenant",
                    "subdomain": "public",
                    "Currency": currency,
                    "on_trial": False,
                    "is_active": True,
                },
            )
        return currency

    def drop_demo_tenant(self):
        with schema_context(get_public_schema_name()):
            demo = Tenant.objects.filter(schema_name="demo").first()
            if demo is not None:
                demo.delete(force_drop=True)

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with patch.dict(os.environ, SAFE_DEMO_ENV):
            with self.assertRaises(CommandError):
                call_command("seed_demo", stdout=io.StringIO())

    @override_settings(DEBUG=True)
    def test_refuses_with_dns_key_set(self):
        for key in ("HOSTINGER_API_KEY", "CLOUDFLARE_API_TOKEN"):
            with self.subTest(key=key):
                with patch.dict(os.environ, {**SAFE_DEMO_ENV, key: "test-key"}):
                    with self.assertRaises(CommandError):
                        call_command("seed_demo", stdout=io.StringIO())

    @override_settings(DEBUG=True)
    def test_refuses_when_another_tenant_has_the_subdomain(self):
        currency = self.setup_public_tenant()
        other = Tenant(
            schema_name="otherdemo",
            arabic_name="Other shop",
            english_name="Other shop",
            subdomain="demo",
            Currency=currency,
            on_trial=False,
            is_active=True,
        )
        other.save(verbosity=0)
        self.addCleanup(other.delete, force_drop=True)

        with patch.dict(os.environ, SAFE_DEMO_ENV):
            with self.assertRaises(CommandError):
                call_command("seed_demo", stdout=io.StringIO())

        self.assertEqual(Tenant.objects.filter(subdomain="demo").count(), 1)
        self.assertFalse(Tenant.objects.filter(schema_name="demo").exists())
        self.assertFalse(Domain.objects.filter(domain="demo.localhost").exists())

    @override_settings(DEBUG=True)
    def test_runs_twice_without_duplicating_or_resetting(self):
        self.setup_public_tenant()
        self.addCleanup(self.drop_demo_tenant)

        first_out = io.StringIO()
        second_out = io.StringIO()
        with patch.dict(os.environ, SAFE_DEMO_ENV):
            call_command("seed_demo", stdout=first_out)
            demo = Tenant.objects.get(schema_name="demo")
            with tenant_context(demo):
                manager = TenantUser.objects.get(email="manager@demo.localhost")
                manager.set_password("changed-password")
                manager.save(update_fields=["password"])
                saved_hash = manager.password
                Product.objects.filter(english_name="Widget").update(current_stock=1)

            call_command("seed_demo", stdout=second_out)

        self.assertEqual(Tenant.objects.filter(schema_name="demo").count(), 1)
        self.assertEqual(
            Domain.objects.filter(domain="demo.localhost", tenant=demo).count(), 1
        )
        with tenant_context(demo):
            self.assertEqual(
                TenantUser.objects.filter(email="manager@demo.localhost").count(), 1
            )
            self.assertEqual(Product.objects.filter(english_name="Widget").count(), 1)
            manager.refresh_from_db()
            self.assertEqual(manager.password, saved_hash)
            self.assertEqual(
                Product.objects.get(english_name="Widget").current_stock, 1
            )

    @override_settings(DEBUG=True)
    def test_refuses_a_demo_user_with_another_role(self):
        currency = self.setup_public_tenant()
        self.addCleanup(self.drop_demo_tenant)
        demo = Tenant(
            schema_name="demo",
            arabic_name="Demo shop",
            english_name="Demo shop",
            subdomain="demo",
            Currency=currency,
            on_trial=False,
            is_active=True,
        )
        demo.save(verbosity=0)
        with tenant_context(demo):
            TenantUser.objects.create(
                username="manager", email="manager@demo.localhost", role="Seller"
            )
        with patch.dict(os.environ, SAFE_DEMO_ENV):
            with self.assertRaises(CommandError):
                call_command("seed_demo", stdout=io.StringIO())
        self.assertFalse(Domain.objects.filter(domain="demo.localhost").exists())
