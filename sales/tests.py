"""Regression tests for the tenant sales APIs. Need PostgreSQL (django-tenants)."""
from datetime import date, timedelta
from decimal import Decimal
import json
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from django_tenants.test.cases import TenantTestCase
from django_tenants.test.client import TenantClient
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from customer.models import Returns_of_customer
from sales.models import (
    CustomerReturn,
    Order,
    OrderItem,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    Returns_of_supplier,
    Supplier,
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


def make_supplier(name):
    return Supplier.objects.create(
        supplier_name=name,
        email=f"{name}@example.com",
        phone_number="1",
        contact_person=name,
        join_date=date(2026, 1, 1),
        address="street",
    )


def make_purchase_item(supplier, quantity):
    order = PurchaseOrder.objects.create(supplier=supplier, expected_delivery=timezone.now())
    return PurchaseOrderItem.objects.create(
        purchase_order=order, item_name="Widget", quantity=quantity, unit_price=Decimal("4.00")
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

    def save_order(self, order=None, **changes):
        """Create an order of two Widgets, or change the given order. Returns the saved order."""
        path = f"/seller/orders/{order.id}/" if order else "/seller/orders/"
        send = self.client.patch if order else self.client.post
        response = send(
            path,
            data=json.dumps(changes if order else self.order_payload(2) | changes),
            content_type="application/json",
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200 if order else 201, response.content)
        return Order.objects.get(pk=response.json()["id"])

    def change_price(self, price):
        Product.objects.filter(pk=self.product.pk).update(price=price)

    def test_order_totals_are_calculated_by_the_server(self):
        self.set_stock(10)
        self.assertEqual(self.save_order().total_amount, 20)

        order = self.save_order(total_amount="0.01", subtotal="0.01", discount="5.00")
        self.assertEqual((order.subtotal, order.total_amount), (20, 15))

        order = self.save_order(order, total_amount="0.01", discount="1.00")
        self.assertEqual((order.subtotal, order.total_amount), (20, 19))

    def test_order_refuses_a_discount_that_is_negative_or_larger_than_the_order(self):
        self.set_stock(10)
        for discount in ("-1.00", "20.01"):
            with self.subTest(discount=discount):
                response = self.post_json(
                    "/seller/orders/",
                    self.order_payload(2) | {"discount": discount},
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("discount", response.json())
        self.assertFalse(Order.objects.exists())
        self.assertStock(10)

    def test_order_keeps_its_sale_price_when_the_product_price_changes(self):
        self.set_stock(10)
        order = self.save_order()
        self.change_price("99.00")

        order = self.save_order(order, items=[{"product_id": self.product.id, "quantity": 3}])
        self.assertEqual(order.total_amount, 30)
        self.assertEqual(self.save_order().total_amount, 198)

    def test_status_change_does_not_touch_the_totals_of_an_old_order(self):
        order = self.make_order()
        Order.objects.filter(pk=order.pk).update(subtotal="12.34", total_amount="12.34")
        order = self.save_order(order, status="paid")
        self.assertEqual((order.status, order.total_amount), ("paid", Decimal("12.34")))

    def test_status_change_keeps_a_total_that_changed_after_the_order_was_loaded(self):
        order = self.make_order()
        update = OrderSerializer.update

        def update_after_a_return(serializer, instance, validated_data):
            Order.objects.filter(pk=order.pk).update(total_amount="10.00")
            return update(serializer, instance, validated_data)

        with patch.object(OrderSerializer, "update", update_after_a_return):
            order = self.save_order(order, status="paid")
        self.assertEqual((order.status, order.total_amount), ("paid", 10))

    def test_order_refuses_a_total_that_does_not_fit_the_database(self):
        self.set_stock(100)
        self.change_price("1000000.00")
        response = self.post_json(
            "/seller/orders/", self.order_payload(100), **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.json())
        self.assertFalse(Order.objects.exists())
        self.assertStock(100)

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

    def test_customer_return_lowers_the_order_total(self):
        self.set_stock(5)
        order = self.save_order(discount="3.00")
        self.change_price("99.00")
        for expected_total in (7, 0):
            response = self.post_json(
                "/seller/costreturns/",
                {"returns": [{"order": order.id, "product": self.product.id, "quantity": 1}]},
                **self.auth_header(self.manager),
            )
            self.assertEqual(response.json()["results"][0]["status"], "success")
            order.refresh_from_db()
            self.assertEqual(order.total_amount, expected_total)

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

    def test_posted_return_allows_only_reason_patch_and_refuses_put_and_delete(self):
        order = self.make_order(quantity=2)
        order.recalculate_totals()
        order_item = order.items.get()
        supplier = make_supplier("sup")
        purchase_item = make_purchase_item(supplier, quantity=3)
        cases = [
            (
                "/customer/returns/",
                "return_reason",
                Returns_of_customer.objects.create(
                    order=order,
                    product=self.product,
                    order_item=order_item,
                    quantity=1,
                    return_reason="damaged",
                ),
                {
                    "order_id": order.id,
                    "product_id": self.product.id,
                    "quantity": 2,
                    "return_reason": "rewritten",
                },
                "customer",
            ),
            (
                "/seller/returns/",
                "return_reason",
                Returns_of_supplier.objects.create(
                    supplier=supplier,
                    purchase_item=purchase_item,
                    quantity=1,
                    return_reason="damaged",
                ),
                {
                    "supplier": supplier.id,
                    "purchase_item": purchase_item.id,
                    "quantity": 2,
                    "return_reason": "rewritten",
                },
                "supplier",
            ),
            (
                "/seller/supplierreturns/",
                "reason",
                SupplierReturn.objects.create(
                    order=purchase_item.purchase_order,
                    product=purchase_item,
                    quantity=1,
                    reason="damaged",
                ),
                {
                    "order": purchase_item.purchase_order_id,
                    "product": purchase_item.id,
                    "quantity": 2,
                    "reason": "rewritten",
                },
                "supplier",
            ),
            (
                "/seller/customerreturns/",
                "reason",
                CustomerReturn.objects.create(
                    order=order,
                    product=self.product,
                    quantity=1,
                    reason="damaged",
                ),
                {
                    "order": order.id,
                    "product": self.product.id,
                    "quantity": 2,
                    "reason": "rewritten",
                },
                "customer",
            ),
        ]

        for base_path, reason_field, record, put_payload, kind in cases:
            path = f"{base_path}{record.id}/"
            with self.subTest(path=path):
                reason_patch = self.client.patch(
                    path,
                    data=json.dumps({reason_field: "updated reason"}),
                    content_type="application/json",
                    **self.auth_header(self.manager),
                )
                self.assertEqual(reason_patch.status_code, 200)
                record.refresh_from_db()
                self.assertEqual(getattr(record, reason_field), "updated reason")
                self.assertEqual(record.quantity, 1)

                quantity_patch = self.client.patch(
                    path,
                    data=json.dumps({"quantity": 2}),
                    content_type="application/json",
                    **self.auth_header(self.manager),
                )
                self.assertEqual(quantity_patch.status_code, 400)
                self.assertEqual(
                    quantity_patch.json()["quantity"],
                    ["A posted return cannot be changed. Only its reason can be edited."],
                )
                record.refresh_from_db()
                self.assertEqual(record.quantity, 1)
                self.assertEqual(getattr(record, reason_field), "updated reason")

                self.assertStock(1)
                order.refresh_from_db()
                self.assertEqual(order.total_amount, Decimal("20.00"))
                if kind == "supplier":
                    purchase_item.refresh_from_db()
                    self.assertEqual(purchase_item.quantity, 3)

                put_response = self.client.put(
                    path,
                    data=json.dumps(put_payload),
                    content_type="application/json",
                    **self.auth_header(self.manager),
                )
                self.assertEqual(put_response.status_code, 405)
                record.refresh_from_db()
                self.assertEqual(record.quantity, 1)
                self.assertEqual(getattr(record, reason_field), "updated reason")

                delete_response = self.client.delete(
                    path, **self.auth_header(self.manager)
                )
                self.assertEqual(delete_response.status_code, 405)
                self.assertTrue(type(record).objects.filter(pk=record.pk).exists())

    def test_customer_return_zero_quantity_is_refused_and_keeps_stock(self):
        order = self.make_order(quantity=2)
        response = self.post_json(
            "/seller/costreturns/",
            {"returns": [{"order": order.id, "product": self.product.id, "quantity": 0}]},
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        result = response.json()["results"][0]
        self.assertEqual(result["status"], "failed")
        self.assertIn("quantity", result["errors"])
        self.assertFalse(CustomerReturn.objects.exists())
        self.assertStock(1)
        self.assertEqual([item.quantity for item in order.items.all()], [2])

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

    def return_to_supplier(self, item, quantity, supplier=None):
        return self.post_json(
            "/seller/returns/",
            {
                "supplier": (supplier or item.purchase_order.supplier).id,
                "purchase_item": item.id,
                "quantity": quantity,
                "return_reason": "damaged",
            },
            **self.auth_header(self.manager),
        )

    def test_single_supplier_return_keeps_its_record_and_checks_the_quantity(self):
        supplier, other_supplier = [make_supplier(name) for name in ("first", "second")]
        item = make_purchase_item(supplier, quantity=3)

        for quantity in (-5, 0, 4):
            with self.subTest(quantity=quantity):
                response = self.return_to_supplier(item, quantity)
                self.assertEqual(response.status_code, 400)
                self.assertIn("quantity", response.json())
        self.assertEqual(self.return_to_supplier(item, 1, other_supplier).status_code, 400)
        self.assertFalse(Returns_of_supplier.objects.exists())

        self.assertEqual(self.return_to_supplier(item, 1).status_code, 201)
        self.assertEqual(self.return_to_supplier(item, 2).status_code, 201)
        self.assertEqual(self.return_to_supplier(item, 1).status_code, 400)
        self.assertEqual(
            list(Returns_of_supplier.objects.order_by("id").values_list("quantity", flat=True)),
            [1, 2],
        )
        item.refresh_from_db()
        self.assertEqual(item.quantity, 0)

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
