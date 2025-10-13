# Create a test client tenant
test_client = Tenant(
    schema_name='test_client',
    arabic_name='عميل تجريبي',
    english_name='Test Client',
    Commercial_Record=67890,
    Activity_Type='تجارة عامة',
    Subscription_Price=99.00,
    Currency='SAR',
    subdomain='test',
    on_trial=True,
    is_active=True,
    no_users=3,
    no_branches=1
)
test_client.save()

# Create domain for the test client
test_domain = Domain(
    domain='test.localhost',
    tenant=test_client,
    is_primary=True
)
test_domain.save()

print(f"Created test client: {test_client.arabic_name}")
print(f"Schema name: {test_client.schema_name}")
print(f"Subdomain: {test_client.subdomain}")