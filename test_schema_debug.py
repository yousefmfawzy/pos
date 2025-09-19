import re

# This is the exact regex from django-tenants
PGSQL_VALID_SCHEMA_NAME = re.compile(r'^(?!pg_).{1,63}$', re.IGNORECASE)

def test_schema_name(name):
    print(f"Testing: '{name}' (length: {len(name)})")
    print(f"Regex match: {bool(PGSQL_VALID_SCHEMA_NAME.match(name))}")
    print(f"Starts with pg_: {name.lower().startswith('pg_')}")
    print()

# Test various names
test_names = [
    "company1",
    "test_company", 
    "company123",
    "a",
    "pg_test",  # This should fail
    "test-company",  # This should pass!
    "test company",  # This should pass!
    "test@company",  # This should pass!
]

for name in test_names:
    test_schema_name(name)
