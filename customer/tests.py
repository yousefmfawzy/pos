from django.test import SimpleTestCase

from customer.models import InvoiceItem
from sales.models import Product


class InvoiceItemStrTests(SimpleTestCase):
    def test_str_uses_product_english_name(self):
        item = InvoiceItem(product=Product(english_name="Widget"), quantity=2)
        self.assertEqual(str(item), "Widget x 2")
