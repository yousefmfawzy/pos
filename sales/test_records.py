"""Regression tests for order cancellation, protected deletes, and invoice totals."""
from decimal import Decimal
import json
from unittest.mock import patch

from django.utils import timezone
from django_tenants.utils import schema_context

from customer.models import Customer, Returns_of_customer
from customer.models import Invoice as CustomerInvoice
from customer.models import InvoiceItem as CustomerInvoiceItem
from sales.models import (
    CustomerReturn,
    Invoice,
    Order,
    OrderItem,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    Returns_of_supplier,
    Supplier,
    SupplierReturn,
    Voucher,
)
from sales.serializers import ProductSerializer
from sales.tests import TenantAPITestCase, make_purchase_item, make_supplier
from tenants.models import Tenant
from tenantusers.models import TenantUser


class RecordProtectionTests(TenantAPITestCase):
    def setUp(self):
        super().setUp()
        self.product = self.make_product("Widget", current_stock=10, min_stock=0)

    def make_product(self, name, price="10.00", current_stock=10, min_stock=0, **extra):
        return Product.objects.create(
            arabic_name=f"arabic {name}",
            english_name=name,
            price=price,
            current_stock=current_stock,
            min_stock=min_stock,
            unit_size="1.00",
            **extra,
        )

    def patch_json(self, path, payload, **extra):
        return self.client.patch(
            path, data=json.dumps(payload), content_type="application/json", **extra
        )

    def put_json(self, path, payload, **extra):
        return self.client.put(
            path, data=json.dumps(payload), content_type="application/json", **extra
        )

    def assertStock(self, quantity, product=None):
        product = product or self.product
        product.refresh_from_db()
        self.assertEqual(product.current_stock, quantity)

    def create_order(self, quantity=2, status="pending", **extra):
        payload = {
            "seller": self.manager.id,
            "status": status,
            "items": [{"product_id": self.product.id, "quantity": quantity}],
            **extra,
        }
        response = self.post_json(
            "/seller/orders/", payload, **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 201, response.content)
        return Order.objects.get(pk=response.json()["id"])

    def test_cancel_restores_stock_normalizes_status_and_keeps_records(self):
        order = self.create_order(quantity=3)
        self.assertStock(7)
        invoice = CustomerInvoice.objects.create(
            order=order, customer_name="Customer", customer_phone="1"
        )

        response = self.patch_json(
            f"/seller/orders/{order.id}/",
            {"status": "Canceled"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200, response.content)
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")
        self.assertStock(10)
        self.assertEqual([item.quantity for item in order.items.all()], [3])
        self.assertEqual(order.subtotal, Decimal("30.00"))
        self.assertEqual(order.total_amount, Decimal("30.00"))
        self.assertTrue(CustomerInvoice.objects.filter(pk=invoice.pk).exists())

        for payload in (
            {"status": "cancelled"},
            {"status": "paid"},
            {"delivery_option": "pickup"},
        ):
            with self.subTest(payload=payload):
                blocked = self.patch_json(
                    f"/seller/orders/{order.id}/",
                    payload,
                    **self.auth_header(self.manager),
                )
                self.assertEqual(blocked.status_code, 400)
                self.assertEqual(
                    blocked.json(), {"status": ["A cancelled order cannot be changed."]}
                )
                self.assertStock(10)

    def test_cancel_with_items_or_discount_is_refused(self):
        order = self.create_order(quantity=2)
        for payload in (
            {
                "status": "cancelled",
                "items": [{"product_id": self.product.id, "quantity": 1}],
            },
            {"status": "cancelled", "discount": "1.00"},
            {"status": "cancelled", "customer": None},
            {"status": "cancelled", "seller": self.manager.id},
        ):
            with self.subTest(payload=payload):
                response = self.patch_json(
                    f"/seller/orders/{order.id}/",
                    payload,
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.json(),
                    {
                        "status": ["Cancel the order without other changes."]
                    },
                )
        order.refresh_from_db()
        self.assertFalse(order.is_cancelled)
        self.assertStock(8)

    def test_delete_order_returns_405(self):
        order = self.create_order(quantity=2)
        response = self.client.delete(
            f"/seller/orders/{order.id}/", **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())
        self.assertEqual(order.items.count(), 1)
        self.assertStock(8)

    def test_both_return_routes_refuse_a_cancelled_order(self):
        order = self.create_order(quantity=2)
        self.patch_json(
            f"/seller/orders/{order.id}/",
            {"status": "cancelled"},
            **self.auth_header(self.manager),
        )

        seller_return = self.post_json(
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
        self.assertEqual(seller_return.status_code, 200)
        result = seller_return.json()["results"][0]
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error"], "This order is cancelled.")

        customer_return = self.post_json(
            "/customer/returns/",
            {
                "order_id": order.id,
                "product_id": self.product.id,
                "quantity": 1,
                "return_reason": "damaged",
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(customer_return.status_code, 400)
        self.assertIn("This order is cancelled.", str(customer_return.json()))

        self.assertStock(10)
        self.assertFalse(CustomerReturn.objects.exists())
        self.assertFalse(Returns_of_customer.objects.exists())

    def test_partial_return_before_cancel_restores_only_remaining_quantity(self):
        order = self.create_order(quantity=5)
        returned = self.post_json(
            "/customer/returns/",
            {
                "order_id": order.id,
                "product_id": self.product.id,
                "quantity": 2,
                "return_reason": "damaged",
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(returned.status_code, 201)
        self.assertStock(7)

        cancelled = self.patch_json(
            f"/seller/orders/{order.id}/",
            {"status": "cancelled"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(cancelled.status_code, 200)
        self.assertStock(10)
        order.refresh_from_db()
        self.assertEqual([item.quantity for item in order.items.all()], [3])
        self.assertEqual(order.total_amount, Decimal("30.00"))

    def test_create_cancelled_order_is_refused(self):
        for status in ("cancelled", "Canceled", "  CANCELLED  "):
            with self.subTest(status=status):
                response = self.post_json(
                    "/seller/orders/",
                    {
                        "seller": self.manager.id,
                        "status": status,
                        "items": [{"product_id": self.product.id, "quantity": 1}],
                    },
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("status", response.json())
        self.assertFalse(Order.objects.exists())
        self.assertStock(10)

    def test_report_excludes_cancelled_orders(self):
        kept = Order.objects.create(
            seller=self.manager, status="completed", total_amount=Decimal("20.00")
        )
        OrderItem.objects.create(order=kept, product=self.product, quantity=2)

        api_cancelled = self.create_order(quantity=3)
        self.patch_json(
            f"/seller/orders/{api_cancelled.id}/",
            {"status": "cancelled"},
            **self.auth_header(self.manager),
        )
        for status, qty, total in (
            ("Canceled", 4, Decimal("40.00")),
            ("  CaNcElEd  ", 5, Decimal("50.00")),
        ):
            order = Order.objects.create(
                seller=self.manager, status=status, total_amount=total
            )
            OrderItem.objects.create(order=order, product=self.product, quantity=qty)

        today = timezone.now().date().isoformat()
        response = self.client.get(
            f"/seller/reports/summary/?date_from={today}&date_to={today}",
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["orders_count"], 1)
        self.assertEqual(data["revenue"], "20.00")
        self.assertEqual(data["items_sold"], 2)
        self.assertEqual(
            data["top_products"],
            [{"product_id": self.product.id, "english_name": "Widget", "quantity": 2}],
        )

    def test_order_line_requires_positive_quantity(self):
        for item in (
            {"product_id": self.product.id},
            {"product_id": self.product.id, "quantity": 0},
        ):
            with self.subTest(item=item):
                response = self.post_json(
                    "/seller/orders/",
                    {"seller": self.manager.id, "status": "pending", "items": [item]},
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("quantity", response.json()["items"][0])
        self.assertFalse(Order.objects.exists())
        self.assertStock(10)

    def test_product_edit_keeps_stock_that_changed_after_loading(self):
        Product.objects.filter(pk=self.product.pk).update(current_stock=5, min_stock=2)
        update = ProductSerializer.update

        def update_after_sale(serializer, instance, validated_data):
            Product.objects.filter(pk=self.product.pk).update(current_stock=1)
            return update(serializer, instance, validated_data)

        with patch.object(ProductSerializer, "update", update_after_sale):
            response = self.patch_json(
                f"/seller/products/{self.product.id}/",
                {"description": "Updated"},
                **self.auth_header(self.manager),
            )
        self.assertEqual(response.status_code, 200, response.content)
        self.product.refresh_from_db()
        self.assertEqual(self.product.description, "Updated")
        self.assertEqual(self.product.current_stock, 1)
        self.assertEqual(self.product.status, "Low Stock")

    def test_deleting_records_in_use_returns_409(self):
        customer = Customer.objects.create(customer_name="Alice", customer_phone=12345)
        seller = self.make_user("seller", "Seller")
        supplier = make_supplier("inuse")
        order = self.create_order(quantity=1, customer=customer.id, seller=seller.id)
        invoice = Invoice.objects.create(supplier=supplier, due_date="2026-12-31")

        with schema_context("public"):
            no_users_before = Tenant.objects.get(
                schema_name=self.tenant.schema_name
            ).no_users

        for path in (
            f"/seller/products/{self.product.id}/",
            f"/customer/customers/{customer.id}/",
            f"/tenuser/tenantusers/{seller.id}/",
            f"/seller/suppliers/{supplier.id}/",
        ):
            with self.subTest(path=path):
                response = self.client.delete(path, **self.auth_header(self.manager))
                self.assertEqual(response.status_code, 409)
                self.assertEqual(
                    response.json(),
                    {
                        "detail": "This record is used by other records and cannot be deleted."
                    },
                )

        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())
        self.assertTrue(Customer.objects.filter(pk=customer.pk).exists())
        self.assertTrue(TenantUser.objects.filter(pk=seller.pk).exists())
        self.assertTrue(Supplier.objects.filter(pk=supplier.pk).exists())
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())
        self.assertTrue(Invoice.objects.filter(pk=invoice.pk).exists())
        with schema_context("public"):
            no_users_after = Tenant.objects.get(
                schema_name=self.tenant.schema_name
            ).no_users
        self.assertEqual(no_users_after, no_users_before)

    def test_unused_deletes_and_supplier_with_only_products(self):
        unused_product = self.make_product("Unused")
        unused_customer = Customer.objects.create(
            customer_name="Unused", customer_phone=54321
        )
        supplier = make_supplier("onlyproducts")
        supplied_product = self.make_product("Supplied", Supplier=supplier)

        for path in (
            f"/seller/products/{unused_product.id}/",
            f"/customer/customers/{unused_customer.id}/",
            f"/seller/suppliers/{supplier.id}/",
        ):
            with self.subTest(path=path):
                response = self.client.delete(path, **self.auth_header(self.manager))
                self.assertEqual(response.status_code, 204)

        self.assertFalse(Product.objects.filter(pk=unused_product.pk).exists())
        self.assertFalse(Customer.objects.filter(pk=unused_customer.pk).exists())
        self.assertFalse(Supplier.objects.filter(pk=supplier.pk).exists())
        supplied_product.refresh_from_db()
        self.assertIsNone(supplied_product.Supplier_id)

    def test_customer_invoice_totals_are_calculated_by_the_server(self):
        response = self.post_json(
            "/customer/invoices/",
            {
                "customer_name": "Customer",
                "customer_phone": "1",
                "tax": "14.00",
                "subtotal": "0.01",
                "total": "0.01",
                "items": [
                    {"product_id": self.product.id, "quantity": 3, "unit_price": "0.01"}
                ],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["items"][0]["unit_price"], "10.00")
        self.assertEqual(data["subtotal"], "30.00")
        self.assertEqual(data["total"], "34.20")

        Product.objects.filter(pk=self.product.pk).update(price="99.00")
        invoice_id = data["id"]
        tax_patch = self.patch_json(
            f"/customer/invoices/{invoice_id}/",
            {"tax": "10.00"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(tax_patch.status_code, 200, tax_patch.content)
        self.assertEqual(tax_patch.json()["subtotal"], "30.00")
        self.assertEqual(tax_patch.json()["total"], "33.00")

        CustomerInvoice.objects.filter(pk=invoice_id).update(total="12.34")
        name_patch = self.patch_json(
            f"/customer/invoices/{invoice_id}/",
            {"customer_name": "Renamed"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(name_patch.status_code, 200, name_patch.content)
        self.assertEqual(name_patch.json()["customer_name"], "Renamed")
        self.assertEqual(name_patch.json()["total"], "12.34")

        rounding_product = self.make_product("Coin", price="1.00")
        rounded = self.post_json(
            "/customer/invoices/",
            {
                "customer_name": "Customer",
                "customer_phone": "1",
                "tax": "0.50",
                "items": [{"product_id": rounding_product.id, "quantity": 1}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(rounded.status_code, 201, rounded.content)
        self.assertEqual(rounded.json()["total"], "1.01")

        null_tax = self.post_json(
            "/customer/invoices/",
            {
                "customer_name": "Customer",
                "customer_phone": "1",
                "tax": None,
                "items": [{"product_id": rounding_product.id, "quantity": 2}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(null_tax.status_code, 201, null_tax.content)
        self.assertEqual(null_tax.json()["total"], "2.00")

    def test_customer_invoice_refuses_too_large_total(self):
        big_subtotal = self.make_product("Huge", price="1000000.00")
        big_taxed = self.make_product("Taxed", price="900000.00")

        for product, tax in ((big_subtotal, "0.00"), (big_taxed, "20.00")):
            with self.subTest(product=product.english_name, tax=tax):
                response = self.post_json(
                    "/customer/invoices/",
                    {
                        "customer_name": "Customer",
                        "customer_phone": "1",
                        "tax": tax,
                        "items": [{"product_id": product.id, "quantity": 100}],
                    },
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.json(), {"items": ["The invoice total is too large."]}
                )
        self.assertFalse(CustomerInvoice.objects.exists())
        self.assertFalse(CustomerInvoiceItem.objects.exists())

    def test_purchase_order_bad_second_line_saves_nothing(self):
        expected = timezone.now().isoformat()
        for bad_line in (
            {"item_name": "Bad", "unit_price": "2.00"},
            {"item_name": "Bad", "quantity": 0, "unit_price": "2.00"},
            {"item_name": "Bad", "quantity": 1, "unit_price": "-1.00"},
        ):
            with self.subTest(bad_line=bad_line):
                response = self.post_json(
                    "/seller/purchasess/",
                    {
                        "expected_delivery": expected,
                        "items": [
                            {"item_name": "Good", "quantity": 2, "unit_price": "5.00"},
                            bad_line,
                        ],
                    },
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
        self.assertFalse(PurchaseOrder.objects.exists())
        self.assertFalse(PurchaseOrderItem.objects.exists())

    def test_items_patch_refused_and_put_without_items_works(self):
        supplier = make_supplier("itemslock")
        expected = timezone.now().isoformat()
        po_response = self.post_json(
            "/seller/purchasess/",
            {
                "supplier": supplier.id,
                "expected_delivery": expected,
                "items": [{"item_name": "Box", "quantity": 2, "unit_price": "5.00"}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(po_response.status_code, 201, po_response.content)
        po_id = po_response.json()["id"]

        sup_inv_response = self.post_json(
            "/seller/supinvoices/",
            {
                "supplier": supplier.id,
                "due_date": "2026-12-31",
                "items": [{"item_name": "Box", "quantity": 2, "unit_price": "5.00"}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(sup_inv_response.status_code, 201, sup_inv_response.content)
        sup_inv_id = sup_inv_response.json()["id"]

        cust_inv_response = self.post_json(
            "/customer/invoices/",
            {
                "customer_name": "Customer",
                "customer_phone": "1",
                "items": [{"product_id": self.product.id, "quantity": 1}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(cust_inv_response.status_code, 201, cust_inv_response.content)
        cust_inv_id = cust_inv_response.json()["id"]

        cases = (
            (
                f"/seller/purchasess/{po_id}/",
                {
                    "supplier": supplier.id,
                    "expected_delivery": expected,
                    "status": "Confirmed",
                    "notes": "updated",
                },
            ),
            (
                f"/seller/supinvoices/{sup_inv_id}/",
                {
                    "supplier": supplier.id,
                    "due_date": "2026-12-31",
                    "status": "Paid",
                    "notes": "updated",
                },
            ),
            (
                f"/customer/invoices/{cust_inv_id}/",
                {
                    "customer_name": "Updated",
                    "customer_phone": "1",
                    "notes": "updated",
                },
            ),
        )

        for path, put_payload in cases:
            with self.subTest(path=path):
                patch_response = self.patch_json(
                    path, {"items": []}, **self.auth_header(self.manager)
                )
                self.assertEqual(patch_response.status_code, 400)
                self.assertEqual(
                    patch_response.json(),
                    {"items": ["Lines cannot be changed after saving."]},
                )

                put_response = self.put_json(
                    path, put_payload, **self.auth_header(self.manager)
                )
                self.assertEqual(put_response.status_code, 200, put_response.content)
                self.assertEqual(put_response.json()["notes"], "updated")

    def test_supplier_invoice_tax_change_recalculates(self):
        supplier = make_supplier("supinv")
        created = self.post_json(
            "/seller/supinvoices/",
            {
                "supplier": supplier.id,
                "due_date": "2026-12-31",
                "tax": "0.00",
                "items": [{"item_name": "Part", "quantity": 1, "unit_price": "10.00"}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(created.status_code, 201, created.content)
        invoice_id = created.json()["id"]
        self.assertEqual(created.json()["total"], "10.00")

        updated = self.patch_json(
            f"/seller/supinvoices/{invoice_id}/",
            {"tax": "14.00"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["subtotal"], "10.00")
        self.assertEqual(updated.json()["total"], "11.40")

        Invoice.objects.filter(pk=invoice_id).update(total="5.55")
        notes_only = self.patch_json(
            f"/seller/supinvoices/{invoice_id}/",
            {"notes": "ok"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(notes_only.status_code, 200, notes_only.content)
        self.assertEqual(notes_only.json()["total"], "5.55")

        rounded = self.post_json(
            "/seller/supinvoices/",
            {
                "supplier": supplier.id,
                "due_date": "2026-12-31",
                "tax": "0.50",
                "items": [{"item_name": "Coin", "quantity": 1, "unit_price": "1.00"}],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(rounded.status_code, 201, rounded.content)
        self.assertEqual(rounded.json()["total"], "1.01")

        too_large = self.post_json(
            "/seller/supinvoices/",
            {
                "supplier": supplier.id,
                "due_date": "2026-12-31",
                "items": [
                    {"item_name": "Huge", "quantity": 100, "unit_price": "1000000.00"}
                ],
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(too_large.status_code, 400)
        self.assertEqual(
            too_large.json(), {"items": ["The invoice total is too large."]}
        )
        self.assertEqual(Invoice.objects.count(), 2)

    def test_voucher_validation_on_patch_and_amount(self):
        supplier = make_supplier("voucher")
        created = self.post_json(
            "/seller/vouchers/",
            {
                "voucher_number": "V-1",
                "voucher_type": "Supplier",
                "date": "2026-01-01",
                "amount": "10.00",
                "supplier": supplier.id,
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(created.status_code, 201, created.content)
        voucher_id = created.json()["id"]

        cleared = self.patch_json(
            f"/seller/vouchers/{voucher_id}/",
            {"supplier": None},
            **self.auth_header(self.manager),
        )
        self.assertEqual(cleared.status_code, 400)
        self.assertIn(
            "Supplier is required for Supplier Payment Voucher.",
            str(cleared.json()),
        )

        notes_patch = self.patch_json(
            f"/seller/vouchers/{voucher_id}/",
            {"notes": "updated"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(notes_patch.status_code, 200, notes_patch.content)
        self.assertEqual(notes_patch.json()["notes"], "updated")

        zero_patch = self.patch_json(
            f"/seller/vouchers/{voucher_id}/",
            {"amount": "0.00"},
            **self.auth_header(self.manager),
        )
        self.assertEqual(zero_patch.status_code, 400)
        self.assertIn("amount", zero_patch.json())

        zero_create = self.post_json(
            "/seller/vouchers/",
            {
                "voucher_number": "V-2",
                "voucher_type": "Supplier",
                "date": "2026-01-01",
                "amount": "0.00",
                "supplier": supplier.id,
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(zero_create.status_code, 400)
        self.assertIn("amount", zero_create.json())
        self.assertEqual(Voucher.objects.count(), 1)

    def test_voucher_type_change_drops_the_details_of_the_old_type(self):
        voucher = Voucher.objects.create(
            voucher_number="V-3",
            voucher_type="Supplier",
            date="2026-01-01",
            amount="10.00",
            supplier=make_supplier("oldtype"),
        )
        for payload, expected in (
            (
                {"voucher_type": "Expense", "category": "Rent", "recipient": "Owner"},
                (None, "Rent", "Owner"),
            ),
            (
                {"voucher_type": "Supplier", "supplier": voucher.supplier_id},
                (voucher.supplier_id, None, None),
            ),
        ):
            with self.subTest(payload=payload):
                response = self.patch_json(
                    f"/seller/vouchers/{voucher.id}/", payload, **self.auth_header(self.manager)
                )
                self.assertEqual(response.status_code, 200, response.content)
                voucher.refresh_from_db()
                self.assertEqual(
                    (voucher.supplier_id, voucher.category, voucher.recipient), expected
                )

    def test_purchases_and_invoices_with_returns_are_kept(self):
        supplier = make_supplier("returned")
        by_line = make_purchase_item(supplier, quantity=5)
        by_order = make_purchase_item(supplier, quantity=5)
        invoice = Invoice.objects.create(supplier=supplier, due_date="2026-12-31")
        Returns_of_supplier.objects.create(
            supplier=supplier,
            purchase_item=by_line,
            invoice=invoice,
            quantity=1,
            return_reason="damaged",
        )
        SupplierReturn.objects.create(order=by_order.purchase_order, product=by_order, quantity=1)

        for path in (
            f"/seller/purchasess/{by_line.purchase_order_id}/",
            f"/seller/purchasess/{by_order.purchase_order_id}/",
            f"/seller/supinvoices/{invoice.id}/",
        ):
            with self.subTest(path=path):
                response = self.client.delete(path, **self.auth_header(self.manager))
                self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(Returns_of_supplier.objects.count(), 1)
        self.assertEqual(SupplierReturn.objects.count(), 1)

        unused = make_purchase_item(supplier, quantity=1).purchase_order
        response = self.client.delete(
            f"/seller/purchasess/{unused.id}/", **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 204)

    def test_product_of_a_full_customer_return_is_kept(self):
        order = self.create_order(quantity=1)
        returned = self.post_json(
            "/customer/returns/",
            {
                "order_id": order.id,
                "product_id": self.product.id,
                "quantity": 1,
                "return_reason": "damaged",
            },
            **self.auth_header(self.manager),
        )
        self.assertEqual(returned.status_code, 201, returned.content)
        self.assertFalse(OrderItem.objects.filter(product=self.product).exists())

        response = self.client.delete(
            f"/seller/products/{self.product.id}/", **self.auth_header(self.manager)
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Returns_of_customer.objects.get().product_id, self.product.id)

    def test_order_edit_needs_product_and_quantity_on_every_line(self):
        order = self.create_order(quantity=2)
        for line, field in (
            ({"product_id": self.product.id}, "quantity"),
            ({"quantity": 1}, "product_id"),
        ):
            with self.subTest(missing=field):
                response = self.patch_json(
                    f"/seller/orders/{order.id}/",
                    {"items": [line]},
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.json(), {"items": [{field: ["This field is required."]}]}
                )
        self.assertStock(8)

    def test_tax_of_an_invoice_with_unknown_prices_cannot_change(self):
        # Like an invoice from before line prices were stored: charged 10, the product is 20 now.
        invoice = CustomerInvoice.objects.create(
            customer_name="Old", customer_phone="1", tax="0", subtotal="10.00", total="10.00"
        )
        CustomerInvoiceItem.objects.create(
            invoice=invoice, product=self.product, quantity=1, unit_price="20.00"
        )
        path = f"/customer/invoices/{invoice.id}/"
        refused = self.patch_json(path, {"tax": "10.00"}, **self.auth_header(self.manager))
        self.assertEqual(refused.status_code, 400)
        self.assertIn("tax", refused.json())

        same_tax = self.patch_json(
            path, {"tax": "0.00", "customer_name": "New"}, **self.auth_header(self.manager)
        )
        self.assertEqual(same_tax.status_code, 200, same_tax.content)
        invoice.refresh_from_db()
        self.assertEqual((invoice.customer_name, invoice.total), ("New", Decimal("10.00")))
