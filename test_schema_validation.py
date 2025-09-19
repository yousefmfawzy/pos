import re

def validate_schema_name(name):
    """Test what makes a valid PostgreSQL schema name"""
    # PostgreSQL schema name requirements:
    # - Must start with letter or underscore
    # - Can contain letters, digits, underscores, dollar signs
    # - Cannot be longer than 63 characters
    # - Cannot contain hyphens or spaces
    
    print(f"Testing schema name: '{name}'")
    
    # Check length
    if len(name) > 63:
        print(f"❌ Too long: {len(name)} characters (max 63)")
        return False
    
    # Check first character
    if not re.match(r'^[a-zA-Z_]', name):
        print(f"❌ Must start with letter or underscore")
        return False
    
    # Check remaining characters
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_$]*$', name):
        print(f"❌ Can only contain letters, digits, underscores, and dollar signs")
        return False
    
    print(f"✅ Valid schema name")
    return True

# Test different names
test_names = [
    "testcompany",
    "test_company", 
    "testcompany123",
    "company1",
    "a",
    "test-company",  # This should fail
]

for name in test_names:
    validate_schema_name(name)
    print()
