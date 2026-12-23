from django.test import SimpleTestCase

from customer.models import InvoiceItem, Returns_of_customer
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

        # Nothing is left after 1 and 3, so the order is removed as it is without a failed item.
        self.assertEqual(self.return_batch(1, 3, 99).status_code, 207)
        self.assertFalse(Order.objects.filter(pk=self.order.pk).exists())
        self.assertEqual(Returns_of_customer.objects.count(), 3)
