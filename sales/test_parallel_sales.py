"""Two sales of the last item at the same moment, on two real database connections."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.db import connection
from django.test import TransactionTestCase
from django_tenants.test.client import TenantClient
from django_tenants.utils import tenant_context

from sales.models import Order, OrderItem, Product
from sales.serializers import lock_products
from tenants.models import Domain, Tenant
from tenantusers.models import TenantUser
from tenantusers.tokens import tenant_refresh_token

WAIT_SECONDS = 10


class ParallelSalesTests(TransactionTestCase):
    def setUp(self):
        # Saving a tenant fires signals that call the DNS provider.
        dns = patch("tenants.signals.get_dns_manager", return_value=None)
        dns.start()
        self.addCleanup(dns.stop)

        host = "parallel.test.com"
        allowed_hosts = patch.object(settings, "ALLOWED_HOSTS", [*settings.ALLOWED_HOSTS, host])
        allowed_hosts.start()
        self.addCleanup(allowed_hosts.stop)

        self.tenant = Tenant(
            schema_name="parallel",
            arabic_name="Parallel",
            english_name="Parallel",
            subdomain="parallel",
            no_users=5,
        )
        self.tenant.save(verbosity=0)
        self.addCleanup(self.tenant.delete, force_drop=True)
        Domain.objects.create(tenant=self.tenant, domain=host)

        with tenant_context(self.tenant):
            self.seller = TenantUser.objects.create(
                username="seller", email="seller@example.com", role="Seller"
            )
            self.product = Product.objects.create(
                arabic_name="last item",
                english_name="Last item",
                price="10.00",
                current_stock=1,
                min_stock=0,
                unit_size="1.00",
            )
            self.token = tenant_refresh_token(self.seller, self.tenant.schema_name).access_token

    def test_only_one_of_two_parallel_sales_gets_the_last_item(self):
        both_validated = Barrier(2, timeout=WAIT_SECONDS)

        def lock_together(product_ids):
            both_validated.wait()
            return lock_products(product_ids)

        def sell():
            # A new thread has its own connection. The request selects the tenant on it.
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f"SET lock_timeout = '{WAIT_SECONDS}s'")
                return TenantClient(self.tenant).post(
                    "/seller/orders/",
                    data=json.dumps(
                        {
                            "seller": self.seller.id,
                            "status": "pending",
                            "items": [{"product_id": self.product.id, "quantity": 1}],
                        }
                    ),
                    content_type="application/json",
                    HTTP_AUTHORIZATION=f"Bearer {self.token}",
                )
            finally:
                connection.close()

        with patch("sales.serializers.lock_products", side_effect=lock_together):
            with ThreadPoolExecutor(max_workers=2) as threads:
                sales = [threads.submit(sell) for _ in range(2)]
                responses = [sale.result(timeout=3 * WAIT_SECONDS) for sale in sales]

        self.assertEqual(sorted(r.status_code for r in responses), [201, 400])
        refused = next(r for r in responses if r.status_code == 400)
        self.assertIn("Not enough stock", str(refused.json()["detail"]))
        with tenant_context(self.tenant):
            self.assertEqual(Order.objects.count(), 1)
            self.assertEqual(OrderItem.objects.count(), 1)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, 0)
