"""The lists must not run more queries when they hold more rows."""
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from customer.models import Customer, Returns_of_customer
from customer.models import Invoice as CustomerInvoice
from customer.models import InvoiceItem as CustomerInvoiceItem
from manager.models import TenantCategory, TenantSubcategory
from sales.models import (
    Invoice,
    InvoiceItem,
    Order,
    OrderItem,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)
from sales.tests import TenantAPITestCase
from tenants.models import MeasureUnit

CHILDREN = 3


class QueryCountTests(TenantAPITestCase):
    def setUp(self):
        super().setUp()
        self.supplier = self.make_supplier("main")

    def make_supplier(self, name):
        return Supplier.objects.create(
            supplier_name=name,
            email=f"{name}@example.com",
            phone_number="1",
            contact_person="Contact",
            join_date="2026-01-01",
            address="Street 1",
        )

    def make_product(self, **relations):
        number = Product.objects.count() + 1
        return Product.objects.create(
            arabic_name=f"arabic {number}",
            english_name=f"english {number}",
            barcode=900000 + number,
            price="10.00",
            current_stock=100,
            min_stock=0,
            unit_size="1.00",
            **relations,
        )

    def make_full_product(self):
        """A product whose category, subcategory, unit and supplier belong to it alone."""
        name = f"p{Product.objects.count() + 1}"
        category = TenantCategory.objects.create(name=f"category {name}")
        return self.make_product(
            category=category,
            subcategory=TenantSubcategory.objects.create(name=f"sub {name}", category=category),
            unit_type=MeasureUnit.objects.create(name=f"unit {name}", abbreviation=name),
            Supplier=self.make_supplier(name),
        )

    def assertRelations(self, data, product):
        self.assertEqual(data["id"], product.id)
        self.assertEqual(
            data["category"], {"id": product.category_id, "name": product.category.name}
        )
        self.assertEqual(
            data["subcategory"], {"id": product.subcategory_id, "name": product.subcategory.name}
        )
        self.assertEqual(
            data["unit_type"],
            {
                "id": product.unit_type_id,
                "name": product.unit_type.name,
                "code": product.unit_type.abbreviation,
            },
        )
        self.assertEqual(
            data["supplier_detail"],
            {"id": product.Supplier_id, "supplier_name": product.Supplier.supplier_name},
        )

    def get_counted(self, path):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(path, **self.auth_header(self.manager))
        self.assertEqual(response.status_code, 200)
        return response.json(), len(queries)

    def assertListQueriesStayFlat(self, path, make_parent, check_row):
        """List 2 and then 6 parents: every row is right and the query count is the same."""
        parents = [make_parent() for _ in range(2)]
        small, small_count = self.get_counted(path)
        parents += [make_parent() for _ in range(4)]
        large, large_count = self.get_counted(path)

        self.assertEqual(len(small), 2)
        self.assertEqual([row["id"] for row in large], [parent.id for parent in parents])
        for row, parent in zip(large, parents):
            check_row(row, parent)
        self.assertEqual(large_count, small_count, f"{path}: 6 rows against 2 rows")

    def assertItemIds(self, row, parent):
        self.assertEqual(len(row["items"]), CHILDREN)
        self.assertEqual(
            [item["id"] for item in row["items"]],
            list(parent.items.order_by("pk").values_list("pk", flat=True)),
        )

    def test_orders(self):
        def make_order():
            order = Order.objects.create(seller=self.manager, status="completed")
            for quantity in range(1, CHILDREN + 1):
                OrderItem.objects.create(
                    order=order, product=self.make_product(), quantity=quantity
                )
            return order

        def check(row, order):
            self.assertItemIds(row, order)
            self.assertEqual(
                [(item["product_id"], item["quantity"]) for item in row["items"]],
                list(order.items.order_by("pk").values_list("product_id", "quantity")),
            )

        self.assertListQueriesStayFlat("/seller/orders/", make_order, check)

    def test_purchase_orders(self):
        def make_purchase_order():
            order = PurchaseOrder.objects.create(
                supplier=self.supplier, expected_delivery=timezone.now()
            )
            for quantity in range(1, CHILDREN + 1):
                PurchaseOrderItem.objects.create(
                    purchase_order=order,
                    item_name=f"PO {order.id} item {quantity}",
                    quantity=quantity,
                    unit_price=Decimal("4.00"),
                )
            return order

        def check(row, order):
            self.assertItemIds(row, order)
            self.assertEqual(row["items"][1]["item_name"], f"PO {order.id} item 2")
            self.assertEqual(row["items"][1]["subtotal"], "8.00")

        self.assertListQueriesStayFlat("/seller/purchasess/", make_purchase_order, check)

    def test_supplier_invoices(self):
        def make_invoice():
            invoice = Invoice.objects.create(supplier=self.supplier, due_date="2026-12-31")
            for quantity in range(1, CHILDREN + 1):
                InvoiceItem.objects.create(
                    invoice=invoice,
                    item_name=f"Invoice {invoice.id} item {quantity}",
                    quantity=quantity,
                    unit_price=Decimal("4.00"),
                )
            return invoice

        def check(row, invoice):
            self.assertItemIds(row, invoice)
            self.assertEqual(row["items"][1]["item_name"], f"Invoice {invoice.id} item 2")
            self.assertEqual(row["items"][1]["subtotal"], 8.0)

        self.assertListQueriesStayFlat("/seller/supinvoices/", make_invoice, check)

    def test_products(self):
        self.assertListQueriesStayFlat(
            "/seller/products/", self.make_full_product, self.assertRelations
        )

    def make_customer_invoice(self, items=CHILDREN):
        invoice = CustomerInvoice.objects.create(customer_name="Customer", customer_phone="1")
        for quantity in range(1, items + 1):
            CustomerInvoiceItem.objects.create(
                invoice=invoice, product=self.make_full_product(), quantity=quantity
            )
        return invoice

    def assertInvoiceItems(self, row, invoice):
        items = list(invoice.items.order_by("pk"))
        self.assertEqual([item["id"] for item in row["items"]], [item.id for item in items])
        for data, item in zip(row["items"], items):
            self.assertEqual(data["quantity"], item.quantity)
            self.assertRelations(data["product"], item.product)

    def test_customer_invoices(self):
        self.assertListQueriesStayFlat(
            "/customer/invoices/", self.make_customer_invoice, self.assertInvoiceItems
        )

    def test_customer_returns_that_only_point_to_an_order_line(self):
        """Rows without their own order and product read both from the order line."""
        customer = Customer.objects.create(customer_name="Customer", customer_phone=1)

        def make_return():
            order = Order.objects.create(seller=self.manager, status="completed")
            line = OrderItem.objects.create(
                order=order, product=self.make_product(), quantity=2
            )
            return Returns_of_customer.objects.create(
                customer=customer, order_item=line, quantity=1, return_reason="damaged"
            )

        def check(row, customer_return):
            line = customer_return.order_item
            self.assertEqual(row["order_id_display"], line.order_id)
            self.assertEqual(row["product_id_display"], line.product_id)

        self.assertListQueriesStayFlat("/customer/returns/", make_return, check)

    def test_customer_invoice_detail(self):
        small = self.make_customer_invoice(items=2)
        large = self.make_customer_invoice(items=6)
        _, small_count = self.get_counted(f"/customer/invoices/{small.id}/")
        data, large_count = self.get_counted(f"/customer/invoices/{large.id}/")
        self.assertInvoiceItems(data, large)
        self.assertEqual(large_count, small_count)

    def test_product_detail_loads_the_relations_with_the_product(self):
        plain = self.make_product()
        full = self.make_full_product()
        for field in ("id", "barcode", "english_name"):
            with self.subTest(lookup=field):
                _, plain_count = self.get_counted(f"/seller/products/{getattr(plain, field)}/")
                data, full_count = self.get_counted(f"/seller/products/{getattr(full, field)}/")
                self.assertRelations(data, full)
                self.assertEqual(full_count, plain_count)

    def test_subcategories(self):
        category = TenantCategory.objects.create(name="subcat test category")

        def make_subcategory(index):
            subcategory = TenantSubcategory.objects.create(
                name=f"sub {index}", category=category
            )
            for _ in range(index):
                self.make_product(category=category, subcategory=subcategory)
            return subcategory

        one = [make_subcategory(0)]
        small, small_count = self.get_counted("/manager/subcategories/")
        many = one + [make_subcategory(i) for i in range(1, 6)]
        large, large_count = self.get_counted("/manager/subcategories/")

        self.assertEqual(len(small), 1)
        self.assertEqual(small[0]["products_count"], 0)
        self.assertEqual([row["id"] for row in large], [sub.id for sub in many])
        self.assertEqual([row["products_count"] for row in large], list(range(len(many))))
        self.assertEqual(large_count, small_count)
