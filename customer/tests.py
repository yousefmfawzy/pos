from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from customer.models import Invoice, InvoiceItem, Returns_of_customer
from customer.serializers import ReturnSerializer
from sales.models import Order, OrderItem, Product
from sales.tests import TenantAPITestCase


class InvoiceItemStrTests(SimpleTestCase):
    def test_str_uses_product_english_name(self):
        item = InvoiceItem(product=Product(english_name="Widget"), quantity=2)
        self.assertEqual(str(item), "Widget x 2")


class CustomerReturnTests(TenantAPITestCase):
    def setUp(self):
        super().setUp()
        self.product = Product.objects.create(
            arabic_name="widget",
            english_name="Widget",
            price="10.00",
            current_stock=1,
            min_stock=0,
            unit_size="1.00",
        )
        self.order = Order.objects.create(seller=self.manager, status="completed")
        self.first, self.second = [
            OrderItem.objects.create(order=self.order, product=self.product, quantity=quantity)
            for quantity in (2, 3)
        ]

    def return_items(self, quantity):
        return self.post_json(
            "/customer/returns/",
            {
                "order_id": self.order.id,
                "product_id": self.product.id,
                "quantity": quantity,
                "return_reason": "damaged",
            },
            **self.auth_header(self.manager),
        )

    def lines_left(self):
        return [item.quantity for item in self.order.items.order_by("pk")]

    def assertStock(self, quantity):
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, quantity)

    def test_return_of_a_product_on_two_lines_uses_one_line(self):
        self.assertEqual(self.return_items(4).status_code, 400)
        self.assertEqual(self.lines_left(), [2, 3])
        self.assertEqual(self.return_items(1).status_code, 201)
        self.assertEqual(self.lines_left(), [1, 3])

        response = self.return_items(3)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["order_id_display"], self.order.id)
        self.assertEqual(response.json()["product_id_display"], self.product.id)
        self.assertEqual(self.lines_left(), [1])
        self.assertEqual(Returns_of_customer.objects.count(), 2)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 10)

    def test_return_skips_a_line_that_is_already_marked_as_returned(self):
        self.first.is_returned = True
        self.first.save()
        self.assertEqual(self.return_items(1).status_code, 201)
        self.assertEqual(self.lines_left(), [2, 2])

    def test_return_of_a_negative_quantity_is_refused(self):
        response = self.return_items(-1)
        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.json())
        self.assertEqual(self.lines_left(), [2, 3])

    def return_batch(self, *quantities):
        return self.post_json(
            "/customer/returns/",
            {
                "order_id": self.order.id,
                "items": [
                    {"product_id": self.product.id, "quantity": q, "return_reason": "damaged"}
                    for q in quantities
                ],
            },
            **self.auth_header(self.manager),
        )

    def test_failed_batch_does_not_remove_an_order_that_was_already_empty(self):
        self.order.items.all().delete()
        self.assertEqual(self.return_batch(1).status_code, 207)
        self.assertTrue(Order.objects.filter(pk=self.order.pk).exists())

    def test_partly_failed_batch_still_updates_the_order(self):
        self.assertEqual(self.return_batch(1, 99).status_code, 207)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 40)
        self.assertStock(2)

        self.assertEqual(self.return_batch(1, 3, 99).status_code, 207)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 0)
        self.assertEqual(self.lines_left(), [])
        self.assertEqual(Returns_of_customer.objects.count(), 3)
        self.assertStock(6)

    def test_return_restocks_product_and_lowers_order_total(self):
        self.order.recalculate_totals()
        response = self.return_items(2)
        self.assertEqual(response.status_code, 201)
        self.assertStock(3)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 30)
        self.assertEqual(self.lines_left(), [3])

    def test_full_return_keeps_order_and_its_invoice(self):
        invoice = Invoice.objects.create(
            order=self.order, customer_name="Customer", customer_phone="1"
        )
        self.assertEqual(self.return_items(2).status_code, 201)
        self.assertEqual(self.return_items(3).status_code, 201)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 0)
        self.assertEqual(self.lines_left(), [])
        self.assertTrue(Invoice.objects.filter(pk=invoice.pk).exists())
        self.assertStock(6)
        self.assertEqual(Returns_of_customer.objects.count(), 2)

    def test_batch_with_bad_item_keeps_and_restocks_only_good_items(self):
        response = self.return_batch(1, 99, 2)
        self.assertEqual(response.status_code, 207)
        data = response.json()
        self.assertEqual(len(data["created"]), 2)
        self.assertEqual([e["index"] for e in data["errors"]], [1])
        self.assertEqual(Returns_of_customer.objects.count(), 2)
        self.assertStock(4)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 20)
        self.assertEqual(self.lines_left(), [1, 1])

    def test_batch_handles_validation_error_during_save(self):
        real_create = ReturnSerializer.create
        calls = 0

        def create_then_fail(serializer, validated_data):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ValidationError("This item cannot be returned.")
            return real_create(serializer, validated_data)

        with patch.object(ReturnSerializer, "create", create_then_fail):
            response = self.return_batch(1, 1)

        self.assertEqual(response.status_code, 207)
        data = response.json()
        self.assertEqual(len(data["created"]), 1)
        self.assertEqual([e["index"] for e in data["errors"]], [1])
        self.assertEqual(Returns_of_customer.objects.count(), 1)
        self.assertStock(2)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total_amount, 40)
        self.assertEqual(self.lines_left(), [1, 3])

    def test_both_return_routes_match(self):
        def run_case(route):
            product = Product.objects.create(
                arabic_name=f"arabic {route}",
                english_name=f"english {route}",
                price="10.00",
                current_stock=1,
                min_stock=0,
                unit_size="1.00",
            )
            order = Order.objects.create(seller=self.manager, status="completed")
            OrderItem.objects.create(order=order, product=product, quantity=2)
            OrderItem.objects.create(order=order, product=product, quantity=3)
            order.recalculate_totals()

            if route == "customer":
                response = self.post_json(
                    "/customer/returns/",
                    {
                        "order_id": order.id,
                        "product_id": product.id,
                        "quantity": 3,
                        "return_reason": "damaged",
                    },
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 201)
            else:
                response = self.post_json(
                    "/seller/costreturns/",
                    {
                        "returns": [
                            {
                                "order": order.id,
                                "product": product.id,
                                "quantity": 3,
                                "reason": "damaged",
                            }
                        ]
                    },
                    **self.auth_header(self.manager),
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["results"][0]["status"], "success")

            product.refresh_from_db()
            order.refresh_from_db()
            return (
                product.current_stock,
                order.total_amount,
                list(order.items.order_by("pk").values_list("quantity", flat=True)),
            )

        self.assertEqual(run_case("customer"), run_case("seller"))
