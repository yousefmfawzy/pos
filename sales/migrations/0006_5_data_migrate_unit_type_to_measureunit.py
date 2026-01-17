# Generated manually to migrate unit_type data

from django.db import migrations

def migrate_unit_type_to_measureunit(apps, schema_editor):
    """
    Migrate Product.unit_type from CharField values to MeasureUnit ForeignKey.
    Creates MeasureUnit records if they don't exist and updates Product records.
    """
    Product = apps.get_model('sales', 'Product')
    MeasureUnit = apps.get_model('tenants', 'MeasureUnit')
    
    # Mapping of old string values to MeasureUnit (name, abbreviation)
    unit_mapping = {
        'gram': ('Gram', 'g'),
        'kilogram': ('Kilogram', 'kg'),
        'liter': ('Liter', 'L'),
        'mililiter': ('Milliliter', 'mL'),
        'piece': ('Piece', 'pcs'),
        'box': ('Box', 'box'),
        'carton': ('Carton', 'carton'),
        'bottle': ('Bottle', 'bottle'),
        'can': ('Can', 'can'),
        'pack': ('Pack', 'pack'),
    }
    
    # Create MeasureUnit records if they don't exist
    measure_units = {}
    for old_value, (name, abbreviation) in unit_mapping.items():
        measure_unit, created = MeasureUnit.objects.get_or_create(
            abbreviation=abbreviation,
            defaults={'name': name, 'is_active': True}
        )
        measure_units[old_value] = measure_unit
    
    # Update Product records
    for product in Product.objects.exclude(unit_type__isnull=True).exclude(unit_type=''):
        old_unit_type = product.unit_type
        if old_unit_type in measure_units:
            product.unit_type_id = measure_units[old_unit_type].id
            product.save(update_fields=['unit_type_id'])

def reverse_migrate_unit_type(apps, schema_editor):
    """
    Reverse migration: convert MeasureUnit ForeignKey back to CharField values.
    """
    Product = apps.get_model('sales', 'Product')
    MeasureUnit = apps.get_model('tenants', 'MeasureUnit')
    
    # Mapping of abbreviation to old string values
    reverse_mapping = {
        'g': 'gram',
        'kg': 'kilogram',
        'L': 'liter',
        'mL': 'mililiter',
        'pcs': 'piece',
        'box': 'box',
        'carton': 'carton',
        'bottle': 'bottle',
        'can': 'can',
        'pack': 'pack',
    }
    
    for product in Product.objects.exclude(unit_type__isnull=True):
        if product.unit_type:
            abbreviation = product.unit_type.abbreviation
            if abbreviation in reverse_mapping:
                # Note: This won't work directly since unit_type is already a ForeignKey
                # This is just for migration rollback structure
                pass

class Migration(migrations.Migration):

    dependencies = [
        ('sales', '0006_paymentmethod_alter_invoice_payment_method_and_more'),
        ('tenants', '0003_measureunit'),
    ]

    operations = [
        migrations.RunPython(
            migrate_unit_type_to_measureunit,
            reverse_migrate_unit_type,
        ),
    ]