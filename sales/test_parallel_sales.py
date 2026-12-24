"""Two requests for the last item at the same moment, on two real database connections."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier, Event
from unittest.mock import patch

from django.conf import settings
from django.db import connection
from django.test import TransactionTestCase
from django_tenants.test.client import TenantClient
from django_tenants.utils import tenant_context

from sales.models import Order, OrderItem, Product, Returns_of_supplier
from sales.serializers import ProductSerializer, ReturnSerializer, lock_products
from sales.tests import make_purchase_item, make_supplier
from tenants.models import Domain, Tenant
from tenantusers.models import TenantUser
from tenantusers.tokens import tenant_refresh_token
from tenantusers.views import TenantUsercreatelistView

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

    def post_twice(self, path, payload):
        """Send the same request from two threads. One must win; return the answer of the other."""

        def post():
            # A new thread has its own connection. The request selects the tenant on it.
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f"SET lock_timeout = '{WAIT_SECONDS}s'")
                return TenantClient(self.tenant).post(
                    path,
                    data=json.dumps(payload),
                    content_type="application/json",
                    HTTP_AUTHORIZATION=f"Bearer {self.token}",
                )
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as threads:
            requests = [threads.submit(post) for _ in range(2)]
            responses = [request.result(timeout=3 * WAIT_SECONDS) for request in requests]

        self.assertEqual(sorted(r.status_code for r in responses), [201, 400])
        return next(r.json() for r in responses if r.status_code == 400)

    def test_only_one_of_two_parallel_sales_gets_the_last_item(self):
        both_validated = Barrier(2, timeout=WAIT_SECONDS)

        def lock_together(product_ids):
            both_validated.wait()
            return lock_products(product_ids)

        with patch("sales.serializers.lock_products", side_effect=lock_together):
            refused = self.post_twice(
                "/seller/orders/",
                {
                    "seller": self.seller.id,
                    "status": "pending",
                    "items": [{"product_id": self.product.id, "quantity": 1}],
                },
            )

        self.assertIn("Not enough stock", str(refused["detail"]))
        with tenant_context(self.tenant):
            self.assertEqual(Order.objects.count(), 1)
            self.assertEqual(OrderItem.objects.count(), 1)
            self.product.refresh_from_db()
            self.assertEqual(self.product.current_stock, 0)

    def test_only_one_of_two_parallel_supplier_returns_takes_the_last_items(self):
        with tenant_context(self.tenant):
            supplier = make_supplier("supplier")
            item = make_purchase_item(supplier, quantity=3)

        both_validated = Barrier(2, timeout=WAIT_SECONDS)
        create = ReturnSerializer.create

        def create_together(serializer, validated_data):
            both_validated.wait()
            return create(serializer, validated_data)

        with patch.object(ReturnSerializer, "create", create_together):
            refused = self.post_twice(
                "/seller/returns/",
                {
                    "supplier": supplier.id,
                    "purchase_item": item.id,
                    "quantity": 2,
                    "return_reason": "damaged",
                },
            )

        self.assertIn("quantity", refused)
        with tenant_context(self.tenant):
            self.assertEqual(Returns_of_supplier.objects.count(), 1)
            item.refresh_from_db()
            self.assertEqual(item.quantity, 1)

    def test_only_one_of_two_parallel_users_gets_the_last_slot(self):
        with tenant_context(self.tenant):
            manager = TenantUser.objects.create(
                username="manager", email="manager@example.com", role="Manager"
            )
            self.token = tenant_refresh_token(manager, self.tenant.schema_name).access_token
        Tenant.objects.filter(pk=self.tenant.pk).update(no_users=1)

        both_validated = Barrier(2, timeout=WAIT_SECONDS)
        perform_create = TenantUsercreatelistView.perform_create

        def create_together(view, serializer):
            # Different users, so that only the quota can refuse one of them.
            name = f"new{both_validated.wait()}"
            serializer.validated_data.update(username=name, email=f"{name}@example.com")
            return perform_create(view, serializer)

        with patch.object(TenantUsercreatelistView, "perform_create", create_together):
            refused = self.post_twice(
                "/tenuser/tenantusers/",
                {
                    "username": "new",
                    "email": "new@example.com",
                    "role": "Seller",
                    "password": "pw-12345",
                },
            )

        self.assertEqual(refused, {"error": "Number of users exceeded"})
        self.assertEqual(Tenant.objects.get(pk=self.tenant.pk).no_users, 0)

    def test_product_edit_keeps_stock_after_a_parallel_sale(self):
        real_update = ProductSerializer.update
        edit_loaded = Event()
        sale_done = Event()

        def update_after_sale(serializer, instance, validated_data):
            edit_loaded.set()
            if not sale_done.wait(timeout=WAIT_SECONDS):
                raise RuntimeError("Parallel sale did not finish in time.")
            return real_update(serializer, instance, validated_data)

        def edit_product():
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f"SET lock_timeout = '{WAIT_SECONDS}s'")
                return TenantClient(self.tenant).patch(
                    f"/seller/products/{self.product.id}/",
                    data=json.dumps({"description": "updated"}),
                    content_type="application/json",
                    HTTP_AUTHORIZATION=f"Bearer {self.token}",
                )
            finally:
                edit_loaded.set()
                connection.close()

        def sell_last_item():
            try:
                if not edit_loaded.wait(timeout=WAIT_SECONDS):
                    raise RuntimeError("Parallel product edit did not start in time.")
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
                sale_done.set()
                connection.close()

        with patch.object(ProductSerializer, "update", update_after_sale):
            with ThreadPoolExecutor(max_workers=2) as threads:
                edit_future = threads.submit(edit_product)
                sale_future = threads.submit(sell_last_item)
                edit_response = edit_future.result(timeout=3 * WAIT_SECONDS)
                sale_response = sale_future.result(timeout=3 * WAIT_SECONDS)

        self.assertEqual(sale_response.status_code, 201)
        self.assertEqual(edit_response.status_code, 200)
        with tenant_context(self.tenant):
            self.product.refresh_from_db()
            self.assertEqual(self.product.description, "updated")
            self.assertEqual(self.product.current_stock, 0)
            self.assertTrue(self.product.suspended)
