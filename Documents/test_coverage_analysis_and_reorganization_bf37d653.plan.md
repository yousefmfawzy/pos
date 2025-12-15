---
name: Test Coverage Analysis and Reorganization
overview: Create a comprehensive list of missing tests per app and reorganize existing tests from the test/ directory into app-specific test files, organizing tests app by app.
todos:
  - id: create_issues_doc
    content: Create ISSUES.md document listing all missing tests per app with detailed breakdown
    status: pending
  - id: create_test_structure
    content: Create test directory structure (tests/ subdirectories) for each app
    status: pending
  - id: move_tenant_tests
    content: Move test/test_tenant_creation.py to tenants/tests/test_tenant_creation.py and convert to Django TestCase
    status: pending
  - id: move_dns_tests
    content: Move test/test_dns_debug.py and test/test_hostinger_api.py to tenants/tests/test_dns_manager.py and merge
    status: pending
  - id: move_schema_tests
    content: Move test/test_schema_debug.py and test/test_schema_validation.py to tenants/tests/test_schema_validation.py and merge
    status: pending
  - id: create_app_tests
    content: Create app/tests/test_views.py for health_check and tenant_debug endpoints
    status: pending
  - id: create_sales_tests
    content: Create sales/tests/ with test_models.py, test_views.py, test_serializers.py structure
    status: pending
  - id: create_customer_tests
    content: Create customer/tests/ with test_models.py and test_views.py
    status: pending
  - id: create_tenantusers_tests
    content: Create tenantusers/tests/ with test_models.py, test_views.py, test_authentication.py, test_permissions.py
    status: pending
  - id: create_tenants_tests
    content: Create tenants/tests/ with comprehensive test files for models, views, DNS, middleware, and signals
    status: pending
  - id: create_custom_auth_tests
    content: Create custom_auth/tests/ with test_models.py and test_views.py
    status: pending
  - id: update_test_config
    content: Update Django test settings if needed and document test organization
    status: pending
---

# Test Coverage Analysis and Reorganization Plan

## Current State Analysis

### Existing Test Files

- **test/** directory contains 5 standalone test scripts:
  - `test_dns_debug.py` - DNS debugging script
  - `test_hostinger_api.py` - Hostinger API connection test
  - `test_schema_debug.py` - Schema name validation test
  - `test_schema_validation.py` - Schema validation test
  - `test_tenant_creation.py` - Tenant creation integration test

### App Test Files Status

All app `tests.py` files are empty (default Django template):

- `app/tests.py` - Empty
- `sales/tests.py` - Empty
- `customer/tests.py` - Empty
- `tenantusers/tests.py` - Empty
- `delivery/tests.py` - Empty
- `kitchen/tests.py` - Empty
- `custom_auth/tests.py` - Empty
- `tenants/tests.py` - Does not exist

## Missing Tests by App

### 1. **app** (Core App)

**Models:** None

**Views:**

- `health_check()` - Health check endpoint
- `tenant_debug()` - Tenant debug endpoint

**Missing Tests:**

- Health check endpoint (database, cache, tenant info)
- Tenant debug endpoint
- Error handling for health check failures

### 2. **sales** (Sales/POS App)

**Models:**

- `Supplier` - Supplier management
- `Product` - Product catalog
- `Order` - Sales orders
- `OrderItem` - Order line items
- `Receipt` - Receipt management
- `PurchaseOrder` - Purchase orders
- `PurchaseOrderItem` - Purchase order items
- `Invoice` - Supplier invoices
- `InvoiceItem` - Invoice line items
- `Returns_of_supplier` - Supplier returns
- `Voucher` - Payment vouchers
- `SupplierReturn` - Supplier return records
- `CustomerReturn` - Customer return records

**Views:**

- `ProductCreateListView` - Product CRUD
- `ProductDetailView` - Product detail (ID/barcode/name lookup)
- `orderCreateListView` - Order CRUD
- `orderDetailView` - Order detail
- `Receiptcraetelistview` - Receipt CRUD
- `receiptDetailView` - Receipt detail
- `suppliercraetelistview` - Supplier CRUD
- `supplierDetailView` - Supplier detail
- `PurchaseOrderListCreateView` - Purchase order CRUD
- `PurchaseDetailView` - Purchase order detail
- `InvoiceListCreateView` - Invoice CRUD
- `InvoiceDetailView` - Invoice detail
- `ReturnCreateListView` - Supplier return CRUD
- `ReturnDetailView` - Supplier return detail
- `VoucherCreateListView` - Voucher CRUD
- `VoucherDetailView` - Voucher detail
- `SupplierReturnMultipleView` - Multiple supplier returns
- `supplierreturnlist` - Supplier return list
- `supplierreturnDetailView` - Supplier return detail
- `costReturnMultipleProductsView` - Multiple customer returns
- `customerreturnlist` - Customer return list
- `customerreturnDetailView` - Customer return detail

**Missing Tests:**

- Model validation and constraints
- Product lookup by ID, barcode, and name
- Order creation with items
- Invoice total calculations
- Purchase order item subtotal calculations
- Supplier return quantity updates
- Customer return stock updates
- Permission checks (IsSeller, IsSellerOrManager, TenantModulePermission)
- Authentication (TenantJWTAuthentication)

### 3. **customer** (Customer Management App)

**Models:**

- `Customer` - Customer records
- `Invoice` - Customer invoices
- `InvoiceItem` - Invoice line items
- `Returns_of_customer` - Customer returns

**Views:**

- `customerCreateListView` - Customer CRUD
- `customerDetailView` - Customer detail
- `InvoiceCreateListView` - Invoice CRUD
- `InvoiceDetailView` - Invoice detail
- `ReturnCreateListView` - Customer return CRUD
- `ReturnDetailView` - Customer return detail

**Missing Tests:**

- Customer model validation
- Invoice total calculations
- Customer return processing
- Permission checks
- Authentication

### 4. **tenantusers** (Tenant User Management App)

**Models:**

- `TenantUser` - Custom user model
- `tenRefreshTokenStore` - Refresh token storage
- `Branch` - Branch management

**Views:**

- `login()` - User login with tenant expiry checks
- `TenantUsercreatelistView` - User CRUD with quota management
- `TenantUserDetailView` - User detail with quota updates
- `BranchCreateListView` - Branch CRUD with quota management
- `branchDetailView` - Branch detail with quota updates

**Missing Tests:**

- User authentication
- Password validation
- Tenant expiry checks (expired, grace period)
- User quota management (no_users)
- Branch quota management (no_branches)
- Module permission checks
- Refresh token management
- Role-based access control

### 5. **delivery** (Delivery App)

**Models:** None

**Views:** None

**Missing Tests:**

- Currently empty app - no tests needed

### 6. **kitchen** (Kitchen App)

**Models:** None

**Views:** None

**Missing Tests:**

- Currently empty app - no tests needed

### 7. **tenants** (Multi-Tenant Management App)

**Models:**

- `Tenant` - Tenant model with expiry logic
- `Domain` - Domain management
- `Client` - Client records

**Views:** (Need to check tenants/views.py)

**Utilities:**

- DNS manager
- Subdomain manager
- Middleware
- Signals

**Missing Tests:**

- Tenant creation and schema creation
- Domain creation and linking
- Tenant expiry checks (trial, subscription)
- DNS record creation
- Subdomain management
- Middleware tenant resolution
- Signal handlers

### 8. **custom_auth** (SaaS Authentication App)

**Models:**

- `SaasUser` - SaaS admin user
- `RefreshTokenStore` - Refresh token storage

**Views:** (Need to check custom_auth/views.py and views_saas.py)

**Missing Tests:**

- SaaS user authentication
- Superuser creation
- Refresh token management
- Permission checks

## Test Reorganization Plan

### Phase 1: Move Existing Tests

1. **test/test_tenant_creation.py** → Move to `tenants/tests/test_tenant_creation.py`
2. **test/test_dns_debug.py** → Move to `tenants/tests/test_dns_manager.py`
3. **test/test_hostinger_api.py** → Move to `tenants/tests/test_dns_manager.py` (merge with DNS tests)
4. **test/test_schema_debug.py** → Move to `tenants/tests/test_schema_validation.py`
5. **test/test_schema_validation.py** → Move to `tenants/tests/test_schema_validation.py` (merge)

### Phase 2: Create Test Structure

Create test directories and organize by app:

- `app/tests/` - Core app tests
- `sales/tests/` - Sales app tests (split into test_models.py, test_views.py, test_serializers.py)
- `customer/tests/` - Customer app tests
- `tenantusers/tests/` - Tenant user tests
- `tenants/tests/` - Tenant management tests
- `custom_auth/tests/` - SaaS auth tests

### Phase 3: Create Test Files

For each app, create:

- `test_models.py` - Model tests
- `test_views.py` - View/API tests
- `test_serializers.py` - Serializer tests (if applicable)
- `test_permissions.py` - Permission tests (if applicable)

## Implementation Steps

1. Create comprehensive issues list document (ISSUES.md)
2. Create test directory structure for each app
3. Move existing tests from test/ to appropriate app directories
4. Convert standalone scripts to proper Django test cases
5. Create test templates for each app based on missing tests list
6. Update test configuration if needed
7. Document test organization structure

## Test Organization Structure

```
app/
  tests/
    test_views.py
sales/
  tests/
    test_models.py
    test_views.py
    test_serializers.py
customer/
  tests/
    test_models.py
    test_views.py
tenantusers/
  tests/
    test_models.py
    test_views.py
    test_authentication.py
    test_permissions.py
tenants/
  tests/
    test_models.py
    test_views.py
    test_dns_manager.py
    test_schema_validation.py
    test_tenant_creation.py
    test_middleware.py
    test_signals.py
custom_auth/
  tests/
    test_models.py
    test_views.py
```

## Notes

- Keep `test/` directory for integration tests that span multiple apps
- All unit tests should be in app-specific test directories
- Use Django TestCase for database tests
- Use APITestCase for API endpoint tests
- Mock external services (DNS API, etc.)