"""Bring databases built from these migrations in line with migration 0007.

0007 changed Product.unit_type from a CharField to a ForeignKey in Django's state only.
A database built from the migrations still has the old varchar column and no unit_type_id
column, so creating a product fails. This migration adds the missing column and lets the
old column be empty. It changes nothing on a database that already has unit_type_id.
"""
from django.db import migrations


def add_unit_type_fk_column(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'sales_product'
            """
        )
        columns = {row[0] for row in cursor.fetchall()}
        if "unit_type_id" in columns:
            return
        cursor.execute("ALTER TABLE sales_product ADD COLUMN unit_type_id bigint NULL")
        cursor.execute(
            """
            ALTER TABLE sales_product
            ADD CONSTRAINT sales_product_unit_type_id_fk_tenants_measureunit
            FOREIGN KEY (unit_type_id) REFERENCES tenants_measureunit (id)
            DEFERRABLE INITIALLY DEFERRED
            """
        )
        cursor.execute(
            "CREATE INDEX sales_product_unit_type_id_idx ON sales_product (unit_type_id)"
        )
        if "unit_type" in columns:
            cursor.execute("ALTER TABLE sales_product ALTER COLUMN unit_type DROP NOT NULL")


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0008_product_subcategory"),
        ("tenants", "0003_measureunit"),
    ]

    operations = [
        migrations.RunPython(add_unit_type_fk_column, migrations.RunPython.noop),
    ]
