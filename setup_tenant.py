import sys
import os
import django
import traceback

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from tenants.models import Tenant, Currency
from custom_auth.models import SaasUser
from tenantusers.models import TenantUser
from django_tenants.utils import schema_context
from django.utils import timezone
from datetime import timedelta

errors = []
success = []

try:
    # Step 1: Get currency
    currency = Currency.objects.filter(is_active=True).first()
    if not currency:
        print("ERROR: No active currency found. Run: python manage.py setup_project")
        sys.exit(1)
    print(f"Using currency: {currency.code}")

    # Step 2: Create Tenant
    print("\n[1] Creating tenant 'ymy'...")
    tenant, tenant_created = Tenant.objects.get_or_create(
        subdomain='ymy',
        defaults={
            'arabic_name': 'يم ي',
            'english_name': 'YMY',
            'schema_name': 'ymy',
            'Commercial_Record': 123456789,
            'Subscription_Price': '99.99',
            'on_trial': True,
            'Start_Date': timezone.now().date(),
            'End_Date': timezone.now().date() + timedelta(days=14),
            'no_users': 10,
            'is_active': True,
            'Currency': currency
        }
    )

    if tenant_created:
        print(f"Tenant 'ymy' created (ID: {tenant.id})")
        success.append(f"Tenant created: {tenant.subdomain}")
    else:
        print(f"Tenant 'ymy' already exists (ID: {tenant.id})")
        success.append(f"Tenant exists: {tenant.subdomain}")

    # Step 3: Create SaaS Admin
    print("\n[2] Creating SaaS admin user...")
    saas_admin, saas_created = SaasUser.objects.get_or_create(
        email='admin@admin.com',
        defaults={
            'username': 'admin',
            'is_admin': True,
            'is_superuser': True,
            'is_active': True
        }
    )
    saas_admin.set_password('123')
    saas_admin.save()

    if saas_created:
        print(f"SaaS admin created: {saas_admin.email}")
        success.append(f"SaaS admin created: {saas_admin.email}")
    else:
        print(f"SaaS admin already exists: {saas_admin.email}")
        success.append(f"SaaS admin exists: {saas_admin.email}")

    # Step 4: Create Tenant Users
    print("\n[3] Creating tenant users for 'ymy'...")
    users_to_create = [
        {'email': 'manager@ymy.com', 'username': 'manager', 'password': '123456', 'role': 'Manager'},
        {'email': 'seller@ymy.com', 'username': 'seller', 'password': '123456', 'role': 'Seller'}
    ]

    with schema_context('ymy'):
        for user_data in users_to_create:
            try:
                user, user_created = TenantUser.objects.get_or_create(
                    email=user_data['email'],
                    defaults={
                        'username': user_data['username'],
                        'role': user_data['role'],
                        'is_active': True
                    }
                )
                user.set_password(user_data['password'])
                user.save()

                if user_created:
                    print(f"Created {user_data['role']} user: {user_data['email']}")
                    success.append(f"User created: {user_data['email']}")
                else:
                    print(f"User already exists: {user_data['email']}")
                    success.append(f"User exists: {user_data['email']}")
            except Exception as e:
                error_msg = f"Failed to create {user_data['email']}: {str(e)}"
                print(f"ERROR: {error_msg}")
                errors.append(error_msg)

    # Summary
    print("\n" + "="*50)
    print("SUMMARY")
    print("="*50)
    if success:
        print("\nSuccess:")
        for msg in success:
            print(f"  - {msg}")
    if errors:
        print("\nErrors:")
        for msg in errors:
            print(f"  - {msg}")
        sys.exit(1)
    else:
        print("\nAll operations completed successfully!")
except Exception as e:
    print(f"\nFatal error: {str(e)}")
    print("\nTraceback:")
    print(traceback.format_exc())
    sys.exit(1)



