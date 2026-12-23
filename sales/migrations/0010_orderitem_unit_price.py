"""Store the sale price on every order line.

Until now the totals were recalculated from the current product price, so a price change also
changed old orders. The sale price of existing lines was never stored. They get the current
product price, which is what the old calculation used.
"""
from django.db import migrations, models
from django.db.models import OuterRef, Subquery


def copy_product_price(apps, schema_editor):
    OrderItem = apps.get_model("sales", "OrderItem")
    Product = apps.get_model("sales", "Product")
    price = Product.objects.filter(pk=OuterRef("product_id")).values("price")[:1]
    OrderItem.objects.update(unit_price=Subquery(price))


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0009_product_unit_type_fk_column"),
    ]

    operations = [
        migrations.AddField(
            model_name="orderitem",
            name="unit_price",
            field=models.DecimalField(
                decimal_places=2,
                help_text="Product price at the time of the sale",
                max_digits=10,
                null=True,
            ),
        ),
        migrations.RunPython(copy_product_price, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="orderitem",
            name="unit_price",
            field=models.DecimalField(
                decimal_places=2,
                help_text="Product price at the time of the sale",
                max_digits=10,
            ),
        ),
    ]
