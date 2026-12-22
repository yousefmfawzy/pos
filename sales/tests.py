"""Regression tests for the tenant sales APIs. Need PostgreSQL (django-tenants)."""
from datetime import timedelta
from decimal import Decimal
import json
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from django_tenants.test.cases import TenantTestCase
from django_tenants.test.client import TenantClient
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from sales.models import (
    CustomerReturn,
    Order,
    OrderItem,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SupplierReturn,
)
from sales.serializers import OrderSerializer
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
        # Keep the test transaction's DB connection open between requests.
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

    def set_stock(self, quantity):
        Product.objects.filter(pk=self.product.pk).update(current_stock=quantity)

    def order_payload(self, *quantities):
        return {
            "seller": self.manager.id,
            "status": "pending",
            "items": [{"product_id": self.product.id, "quantity": q} for q in quantities],
        }

    def assertStock(self, quantity):
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, quantity)

    def test_order_with_repeated_product_lines_subtracts_every_line(self):
        self.set_stock(5)
        response = self.post_json(
            "/seller/orders/", self.order_payload(2, 1), **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 201)
        self.assertStock(2)

    def test_repeated_product_lines_cannot_exceed_stock_together(self):
        self.set_stock(5)
        response = self.post_json(
            "/seller/orders/", self.order_payload(3, 3), **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 400)
        self.assertStock(5)
        self.assertFalse(Order.objects.exists())

    def test_order_uses_the_stock_at_save_time_not_at_validation(self):
        self.set_stock(5)
        serializer = OrderSerializer(data=self.order_payload(3))
        serializer.is_valid(raise_exception=True)
        self.set_stock(4)  # another order was saved in between
        serializer.save()
        self.assertStock(1)

    def test_order_fails_when_stock_ran_out_after_validation(self):
        self.set_stock(5)
        serializer = OrderSerializer(data=self.order_payload(3))
        serializer.is_valid(raise_exception=True)
        self.set_stock(2)
        with self.assertRaises(ValidationError):
            serializer.save()
        self.assertStock(2)
        self.assertFalse(Order.objects.exists())

    def test_order_edit_returns_the_old_quantity_before_taking_the_new_one(self):
        order = self.make_order(quantity=2)  # stock left: 1
        response = self.client.put(
            f"/seller/orders/{order.id}/",
            data=json.dumps(self.order_payload(3)),
            content_type="application/json",
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        self.assertStock(0)
        self.assertEqual([i.quantity for i in order.items.all()], [3])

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
        result = response.json()["results"][0]
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["new_current_stock"], 2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 2)
        self.assertEqual(self.product.min_stock, 0)

    def test_customer_return_of_a_product_on_two_lines_uses_one_line(self):
        order = self.make_order(quantity=2)
        OrderItem.objects.create(order=order, product=self.product, quantity=3)

        def return_items(quantity):
            response = self.post_json(
                "/seller/costreturns/",
                {
                    "returns": [
                        {"order": order.id, "product": self.product.id, "quantity": quantity}
                    ]
                },
                **self.auth_header(self.manager),
            )
            self.assertEqual(response.status_code, 200)
            return response.json()["results"][0]

        def lines_left():
            return [item.quantity for item in order.items.order_by("pk")]

        refused = return_items(4)
        self.assertEqual(refused["error"], "Return quantity exceeds ordered quantity.")
        self.assertEqual(lines_left(), [2, 3])
        self.assertEqual(return_items(1)["new_order_quantity"], 1)
        self.assertEqual(lines_left(), [1, 3])
        self.assertEqual(return_items(3)["new_order_quantity"], 0)
        self.assertEqual(lines_left(), [1])
        self.assertStock(5)

    def test_customer_return_edit_accepts_a_product_on_two_lines(self):
        order = self.make_order(quantity=2)
        OrderItem.objects.create(order=order, product=self.product, quantity=3)
        customer_return = CustomerReturn.objects.create(
            order=order, product=self.product, quantity=1, reason="damaged"
        )

        def edit(quantity):
            return self.client.put(
                f"/seller/customerreturns/{customer_return.id}/",
                data=json.dumps(
                    {"order": order.id, "product": self.product.id, "quantity": quantity}
                ),
                content_type="application/json",
                **self.auth_header(self.manager),
            )

        self.assertEqual(edit(4).status_code, 400)
        self.assertEqual(edit(3).status_code, 200)
        customer_return.refresh_from_db()
        self.assertEqual(customer_return.quantity, 3)

    def test_bulk_return_endpoints_require_authentication(self):
        for path in ("/seller/costreturns/", "/seller/supreturns/"):
            with self.subTest(path=path):
                response = self.post_json(path, {"returns": []})
                self.assertEqual(response.status_code, 401)

    def test_supplier_return_missing_purchase_order_item_fails(self):
        po_one = PurchaseOrder.objects.create(expected_delivery=timezone.now())
        po_two = PurchaseOrder.objects.create(expected_delivery=timezone.now())
        other_item = PurchaseOrderItem.objects.create(
            purchase_order=po_two,
            item_name="Widget",
            quantity=3,
            unit_price=Decimal("4.00"),
        )
        response = self.post_json(
            "/seller/supreturns/",
            {"returns": [{"order": po_one.id, "product": other_item.id, "quantity": 1}]},
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()["results"][0]
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error"], "Product not found in this purchase order.")
        self.assertFalse(SupplierReturn.objects.exists())

    def test_supplier_return_excess_quantity_fails_and_keeps_quantity(self):
        po = PurchaseOrder.objects.create(expected_delivery=timezone.now())
        po_item = PurchaseOrderItem.objects.create(
            purchase_order=po,
            item_name="Widget",
            quantity=2,
            unit_price=Decimal("4.00"),
        )
        response = self.post_json(
            "/seller/supreturns/",
            {"returns": [{"order": po.id, "product": po_item.id, "quantity": 5}]},
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()["results"][0]
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error"], "Return quantity exceeds purchased quantity.")
        po_item.refresh_from_db()
        self.assertEqual(po_item.quantity, 2)
        self.assertFalse(SupplierReturn.objects.exists())

    def test_full_supplier_return_keeps_the_return_history(self):
        po = PurchaseOrder.objects.create(expected_delivery=timezone.now())
        po_item = PurchaseOrderItem.objects.create(
            purchase_order=po,
            item_name="Widget",
            quantity=3,
            unit_price=Decimal("4.00"),
        )

        def return_items(quantity):
            response = self.post_json(
                "/seller/supreturns/",
                {"returns": [{"order": po.id, "product": po_item.id, "quantity": quantity}]},
                **self.auth_header(self.manager),
            )
            self.assertEqual(response.status_code, 200)
            return response.json()["results"][0]

        self.assertEqual(return_items(1)["new_order_quantity"], 2)
        self.assertEqual(return_items(2)["new_order_quantity"], 0)
        self.assertEqual(
            list(SupplierReturn.objects.order_by("id").values_list("quantity", flat=True)),
            [1, 2],
        )
        po_item.refresh_from_db()
        self.assertEqual(po_item.quantity, 0)
        self.assertEqual(return_items(1)["status"], "failed")

    def test_customer_return_rolls_back_when_stock_update_fails(self):
        order = self.make_order(quantity=2)
        order_item = OrderItem.objects.get(order=order, product=self.product)
        with patch("sales.views.Product.objects.filter", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.post_json(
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
        self.assertFalse(CustomerReturn.objects.exists())
        order_item.refresh_from_db()
        self.assertEqual(order_item.quantity, 2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 1)

    def test_sales_summary_report_for_manager(self):
        low_product = Product.objects.create(
            arabic_name="منتج منخفض",
            english_name="Gadget",
            price="15.00",
            current_stock=2,
            min_stock=5,
            unit_size="1.00",
        )
        Product.objects.create(
            arabic_name="منتج موقوف",
            english_name="SuspendedItem",
            price="8.00",
            current_stock=0,
            min_stock=5,
            unit_size="1.00",
            suspended=True,
        )
        order_one = Order.objects.create(
            seller=self.manager, status="completed", total_amount=Decimal("25.50")
        )
        order_two = Order.objects.create(
            seller=self.manager, status="completed", total_amount=Decimal("10.00")
        )
        OrderItem.objects.create(order=order_one, product=self.product, quantity=2)
        OrderItem.objects.create(order=order_two, product=low_product, quantity=3)

        today = timezone.now().date().isoformat()
        response = self.client.get(
            f"/seller/reports/summary/?date_from={today}&date_to={today}",
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["date_from"], today)
        self.assertEqual(data["date_to"], today)
        self.assertEqual(data["orders_count"], 2)
        self.assertEqual(data["revenue"], "35.50")
        self.assertEqual(data["items_sold"], 5)
        self.assertEqual(
            data["top_products"],
            [
                {"product_id": low_product.id, "english_name": "Gadget", "quantity": 3},
                {"product_id": self.product.id, "english_name": "Widget", "quantity": 2},
            ],
        )
        self.assertEqual(
            data["low_stock"],
            [
                {
                    "product_id": low_product.id,
                    "english_name": "Gadget",
                    "current_stock": 2,
                    "min_stock": 5,
                }
            ],
        )

        future_day = (timezone.now().date() + timedelta(days=30)).isoformat()
        empty_response = self.client.get(
            f"/seller/reports/summary/?date_from={future_day}",
            **self.auth_header(self.manager),
        )
        self.assertEqual(empty_response.status_code, 200)
        empty_data = empty_response.json()
        self.assertEqual(empty_data["orders_count"], 0)
        self.assertEqual(empty_data["revenue"], "0.00")
        self.assertEqual(empty_data["items_sold"], 0)
        self.assertEqual(empty_data["top_products"], [])

    def test_sales_summary_report_requires_manager_and_valid_dates(self):
        unauth = self.client.get("/seller/reports/summary/")
        self.assertEqual(unauth.status_code, 401)

        seller = self.make_user("seller", "Seller")
        forbidden = self.client.get(
            "/seller/reports/summary/", **self.auth_header(seller)
        )
        self.assertEqual(forbidden.status_code, 403)

        bad_date = self.client.get(
            "/seller/reports/summary/?date_from=not-a-date",
            **self.auth_header(self.manager),
        )
        self.assertEqual(bad_date.status_code, 400)
        self.assertIn("error", bad_date.json())

        reversed_range = self.client.get(
            "/seller/reports/summary/?date_from=2026-05-10&date_to=2026-05-01",
            **self.auth_header(self.manager),
        )
        self.assertEqual(reversed_range.status_code, 400)
        self.assertIn("error", reversed_range.json())
