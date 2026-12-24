"""Store the product price on every customer invoice line and protect records in use.

Existing lines get the current product price, because the price at the time of the invoice was
never stored. The stored totals of existing invoices are not touched.
"""
import django.db.models.deletion
from django.db import migrations, models
from django.db.models import OuterRef, Subquery


def copy_product_price(apps, schema_editor):
    InvoiceItem = apps.get_model("customer", "InvoiceItem")
    Product = apps.get_model("sales", "Product")
    price = Product.objects.filter(pk=OuterRef("product_id")).values("price")[:1]
    InvoiceItem.objects.update(unit_price=Subquery(price))


class Migration(migrations.Migration):

    dependencies = [
        ("customer", "0007_alter_returns_of_customer_customer"),
        ("sales", "0011_protect_records"),
    ]

    operations = [
        migrations.AddField(
            model_name="invoiceitem",
            name="unit_price",
            field=models.DecimalField(
                decimal_places=2,
                help_text="Product price when the invoice was created",
                max_digits=10,
                null=True,
            ),
        ),
        migrations.RunPython(copy_product_price, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="invoiceitem",
            name="unit_price",
            field=models.DecimalField(
                decimal_places=2,
                help_text="Product price when the invoice was created",
                max_digits=10,
            ),
        ),
        migrations.AlterField(
            model_name="invoice",
            name="order",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="sales.order",
            ),
        ),
        migrations.AlterField(
            model_name="invoiceitem",
            name="product",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="sales.product"
            ),
        ),
        migrations.AlterField(
            model_name="returns_of_customer",
            name="customer",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="customer.customer",
            ),
        ),
    ]
