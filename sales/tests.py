"""Regression tests for the tenant sales APIs. Need PostgreSQL (django-tenants)."""
import json
from unittest.mock import patch

from django.test import override_settings
from django_tenants.test.cases import TenantTestCase
from django_tenants.test.client import TenantClient
from rest_framework_simplejwt.tokens import RefreshToken

from sales.models import CustomerReturn, Order, OrderItem, Product
from tenantusers.models import TenantUser
from tenantusers.tokens import tenant_refresh_token


class TenantAPITestCase(TenantTestCase):
    """A test tenant, a Manager user and a client that sends the tenant Host header."""

    @classmethod
    def setUpClass(cls):
        # Creating and deleting the test tenant fires signals that call the DNS provider.
        # Tests must never touch real DNS records.
        dns = patch("tenants.signals.get_dns_manager", return_value=None)
        dns.start()
        cls.addClassCleanup(dns.stop)
        super().setUpClass()

    @classmethod
    def setup_tenant(cls, tenant):
        tenant.arabic_name = "Test Tenant"
        tenant.english_name = "Test Tenant"
        tenant.subdomain = "testtenant"
        tenant.no_users = 5

    def setUp(self):
        super().setUp()
        # DebugTenantMiddleware closes the DB connection after each response when
        # DATABASE_CONNECTION_MAX_AGE == 0, which would break the test transaction.
        keep_connection = override_settings(DATABASE_CONNECTION_MAX_AGE=None)
        keep_connection.enable()
        self.addCleanup(keep_connection.disable)
        self.client = TenantClient(self.tenant)
        self.manager = self.make_user("manager", "Manager")

    def make_user(self, username, role):
        return TenantUser.objects.create(
            username=username, email=f"{username}@example.com", role=role
        )

    def auth_header(self, user, schema_name=None):
        refresh = tenant_refresh_token(user, schema_name or self.tenant.schema_name)
        return {"HTTP_AUTHORIZATION": f"Bearer {refresh.access_token}"}

    def unbound_auth_header(self, user):
        """A token without a tenant claim, like the ones issued before tenant binding."""
        return {"HTTP_AUTHORIZATION": f"Bearer {RefreshToken.for_user(user).access_token}"}

    def post_json(self, path, payload, **extra):
        return self.client.post(
            path, data=json.dumps(payload), content_type="application/json", **extra
        )


class SalesRegressionTests(TenantAPITestCase):
    def setUp(self):
        super().setUp()
        self.product = Product.objects.create(
            arabic_name="منتج تجريبي",
            english_name="Widget",
            price="10.00",
            current_stock=1,
            min_stock=0,
            unit_size="1.00",
        )

    def make_order(self, quantity=2):
        order = Order.objects.create(seller=self.manager, status="completed")
        OrderItem.objects.create(order=order, product=self.product, quantity=quantity)
        return order

    def test_order_with_insufficient_stock_returns_400(self):
        response = self.post_json(
            "/seller/orders/",
            {
                "seller": self.manager.id,
                "status": "pending",
                "items": [{"product_id": self.product.id, "quantity": 5}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Widget", str(response.json()["detail"]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 1)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(OrderItem.objects.exists())

    def test_product_lookup_by_name(self):
        response = self.client.get(
            "/seller/products/widget/", **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], self.product.id)

    def test_ambiguous_product_name_is_rejected(self):
        Product.objects.create(
            arabic_name="widget",
            english_name="Other product",
            price="5.00",
            current_stock=1,
            min_stock=0,
            unit_size="1.00",
        )
        response = self.client.get(
            "/seller/products/widget/", **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 400)

    def test_customer_return_list_shows_customer_returns(self):
        order = self.make_order()
        CustomerReturn.objects.create(
            order=order, product=self.product, quantity=1, reason="damaged"
        )
        response = self.client.get(
            "/seller/customerreturns/", **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["order"], order.id)

    def test_customer_return_restocks_current_stock(self):
        order = self.make_order(quantity=2)
        response = self.post_json(
            "/seller/costreturns/",
            {
                "returns": [
                    {
                        "order": order.id,
                        "product": self.product.id,
                        "quantity": 1,
                        "reason": "damaged",
                    }
                ]
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["status"], "success")
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 2)
        self.assertEqual(self.product.min_stock, 0)

    def test_bulk_return_endpoints_require_authentication(self):
        for path in ("/seller/costreturns/", "/seller/supreturns/"):
            with self.subTest(path=path):
                response = self.post_json(path, {"returns": []})
                self.assertEqual(response.status_code, 401)
