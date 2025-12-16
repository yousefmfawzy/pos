---
name: SaaS Multi-Tenant Features
overview: "Implement eight new features: currency management, payment method management, measure units, business categories, tenant deletion with subdomain cleanup, manager-specific categories, tenant data backup functionality, and request monitoring system."
todos:
  - id: currency_model
    content: Create Currency model in tenants/models.py and add API endpoints for CRUD operations
    status: in_progress
  - id: update_tenant_currency
    content: Update Tenant model to use ForeignKey to Currency instead of CharField choices
    status: pending
  - id: payment_method_model
    content: Create PaymentMethod model in sales/models.py and add Manager API endpoints for CRUD operations
    status: pending
  - id: update_order_payment_type
    content: Update Order model to use ForeignKey to PaymentMethod instead of CharField choices
    status: pending
  - id: update_invoice_payment_method
    content: Update Invoice models (sales and customer) to use ForeignKey to PaymentMethod instead of CharField choices
    status: pending
  - id: update_voucher_payment_method
    content: Update Voucher model to use ForeignKey to PaymentMethod instead of CharField choices
    status: pending
  - id: measure_units
    content: Create MeasureUnit model and API endpoints, update Product model to use ForeignKey
    status: pending
  - id: business_categories
    content: Create BusinessCategory model and API endpoints for SaaS admin
    status: pending
  - id: tenant_deletion
    content: Enhance tenant deletion to remove both frontend and backend subdomain DNS records
    status: pending
  - id: manager_categories
    content: Create TenantCategory model in sales app and add Manager API endpoints for category management
    status: pending
  - id: update_product_category
    content: Update Product model to use ForeignKey to TenantCategory instead of hardcoded choices
    status: pending
  - id: backup_functionality
    content: Implement tenant backup functionality with SQL file generation and download for both SaaS admin and Manager
    status: pending
  - id: monitoring_system
    content: Create request monitoring system in app/ to track all requests from tenants and SaaS admin
    status: pending
---

# SaaS Multi-Tenant Features Implementation Plan

## Overview

This plan implements eight new features for the SaaS POS system:

1. [Currency management for tenants](#1-currency-management)
2. [Payment method management for tenants](#2-payment-method-management)
3. [Measure units management](#3-measure-units-management)
4. [Business categories management](#4-business-categories-management)
5. [Tenant deletion with subdomain cleanup](#5-tenant-deletion-with-subdomain-cleanup)
6. [Manager-specific product categories](#6-manager-specific-categories)
7. [Tenant data backup functionality](#7-tenant-data-backup)
8. [Request monitoring system](#8-request-monitoring-system)

## Architecture Decisions

### Database Models

- All new models will be in the `tenants` app (public schema) for SaaS-level configuration
- Tenant-specific models (like TenantCategory, PaymentMethod) will be in tenant schemas
- Use ForeignKey relationships instead of hardcoded choices for better flexibility

### API Structure

- SaaS admin endpoints: `/ten/` prefix (existing pattern)
- Manager endpoints: tenant-scoped endpoints
- Permissions: `IsAdminUser` for SaaS admin, `IsManager` for manager operations

## Implementation Details


### 1. Currency Management

**Models** (`tenants/models.py`):

- Create `Currency` model with fields: `code` (CharField, unique), `name` (CharField), `symbol` (CharField), `is_active` (BooleanField)
- Update `Tenant` model: Change `Currency` field from CharField with choices to ForeignKey to Currency model

**API Endpoints** (`tenants/views.py`, `tenants/urls.py`):

- `GET /ten/currencies/` - List all currencies (SaaS admin)
- `POST /ten/currencies/` - Create new currency (SaaS admin)
- `GET /ten/currencies/<id>/` - Get currency details
- `PUT/PATCH /ten/currencies/<id>/` - Update currency
- `DELETE /ten/currencies/<id>/` - Delete currency (soft delete via is_active)

**Serializers** (`tenants/serializers.py`):

- Create `CurrencySerializer` with validation
- Update `TenantSerializer` to handle currency selection

**Admin** (`tenants/admin.py`):

- Register Currency model in Django admin

**Migration**:

- Create migration to add Currency model
- Data migration to create initial currencies from existing choices
- Migration to convert Tenant.Currency to ForeignKey

##
##
### 2. Payment Method Management

**Models** (`sales/models.py` - tenant schema):

- Create `PaymentMethod` model with fields:
  - `name` (CharField) - Display name (e.g., "Cash", "Credit Card", "KNET")
  - `code` (CharField, unique) - Internal code/identifier (e.g., "cash", "card", "knet")
  - `description` (TextField, optional) - Optional description
  - `is_active` (BooleanField, default=True) - Enable/disable payment method
  - `display_order` (IntegerField, default=0) - Order for display in frontend
  - `requires_confirmation` (BooleanField, default=False) - Whether payment requires manual confirmation
  - `icon` (CharField, optional) - Icon name or class for frontend display
  - `created_at` (DateTimeField, auto_now_add=True)
  - `updated_at` (DateTimeField, auto_now=True)

**API Endpoints** (`sales/views.py`, `sales/urls.py`):

- `GET /seller/payment-methods/` - List all payment methods for current tenant (Manager)
- `POST /seller/payment-methods/` - Create new payment method (Manager)
- `GET /seller/payment-methods/<id>/` - Get payment method details
- `PUT/PATCH /seller/payment-methods/<id>/` - Update payment method (Manager)
- `DELETE /seller/payment-methods/<id>/` - Delete payment method (Manager, soft delete via is_active)
- `GET /seller/payment-methods/active/` - List only active payment methods (for use in forms/dropdowns)

**Serializers** (`sales/serializers.py`):

- Create `PaymentMethodSerializer` with validation
- Ensure `code` field is unique within tenant scope
- Include `display_order` for sorting

**Update Models** (`sales/models.py`, `customer/models.py`):

- Update `Order.payment_type` from CharField with choices to ForeignKey to PaymentMethod
- Update `Invoice.payment_method` (in sales app) from CharField with choices to ForeignKey to PaymentMethod
- Update `Voucher.payment_method` from CharField with choices to ForeignKey to PaymentMethod
- Update `customer.Invoice.payment_method` from CharField to ForeignKey to PaymentMethod (from sales app)

**Migrations**:

- Create migration to add PaymentMethod model
- Data migration to create initial payment methods from existing choices:
  - From `Order.payment_type`: 'cash', 'card', 'knet', 'credit'
  - From `Invoice.payment_method`: 'Cash', 'Bank Transfer', 'CreditCard', 'Check'
  - From `Voucher.payment_method`: 'Cash', 'Bank Transfer', 'Check', 'CreditCard'
  - Consolidate duplicates (e.g., 'Cash' and 'cash' should become one PaymentMethod)
- Migration to convert `Order.payment_type` to ForeignKey
- Migration to convert `Invoice.payment_method` (sales) to ForeignKey
- Migration to convert `Voucher.payment_method` to ForeignKey
- Migration to convert `customer.Invoice.payment_method` to ForeignKey

**Admin** (`sales/admin.py`):

- Register PaymentMethod model in Django admin
- Add filters: `is_active`, `created_at`
- Add search: `name`, `code`
- Add list display: `name`, `code`, `is_active`, `display_order`

**Permissions**:

- Use `IsManager` permission class for all payment method endpoints
- Payment methods are tenant-scoped (each tenant manages their own)

**Frontend Integration**:

- Payment methods should be selectable in:
  - Order creation/editing forms
  - Invoice creation/editing forms
  - Voucher creation/editing forms
  - Customer invoice forms
- Display payment methods sorted by `display_order`
- Show only active payment methods in forms (unless editing existing records)
##
##
### 3. Measure Units Management

**Models** (`tenants/models.py`):

- Create `MeasureUnit` model with fields: `name` (CharField), `abbreviation` (CharField, unique), `is_active` (BooleanField)

**API Endpoints** (`tenants/views.py`, `tenants/urls.py`):

- `GET /ten/measure-units/` - List all measure units (SaaS admin)
- `POST /ten/measure-units/` - Create new measure unit (SaaS admin)
- `GET /ten/measure-units/<id>/` - Get measure unit details
- `PUT/PATCH /ten/measure-units/<id>/` - Update measure unit
- `DELETE /ten/measure-units/<id>/` - Delete measure unit

**Serializers** (`tenants/serializers.py`):

- Create `MeasureUnitSerializer`

**Admin** (`tenants/admin.py`):

- Register MeasureUnit model in Django admin

**Update Product Model** (`sales/models.py`):

- Change `unit_type` from CharField with choices to ForeignKey to MeasureUnit
- Create migration for this change
- Data migration to create measure units from existing choices and link products

##
##
### 4. Business Categories Management

**Models** (`tenants/models.py`):

- Create `BusinessCategory` model with fields: `name` (CharField), `description` (TextField, optional), `is_active` (BooleanField)

**API Endpoints** (`tenants/views.py`, `tenants/urls.py`):

- `GET /ten/business-categories/` - List all business categories (SaaS admin)
- `POST /ten/business-categories/` - Create new business category (SaaS admin)
- `GET /ten/business-categories/<id>/` - Get business category details
- `PUT/PATCH /ten/business-categories/<id>/` - Update business category
- `DELETE /ten/business-categories/<id>/` - Delete business category

**Serializers** (`tenants/serializers.py`):

- Create `BusinessCategorySerializer`

**Admin** (`tenants/admin.py`):

- Register BusinessCategory model in Django admin

##
##
### 5. Tenant Deletion with Subdomain Cleanup

**Enhance TenantDetailView** (`tenants/views.py`):

- Override `delete()` method in `TenantDetailView`
- Steps:

1. Get all Domain records for the tenant (both frontend and backend)
2. Delete DNS records for both subdomains using `dns_manager.delete_subdomain_cname()` for each domain
3. Delete all Domain records from database
4. Drop the tenant schema using `connection.execute(f'DROP SCHEMA IF EXISTS {tenant.schema_name} CASCADE')`
5. Delete the Tenant record
6. Return appropriate response

**DNS Manager Updates** (`tenants/dns_manager.py`):

- Update `delete_subdomain_cname()` to handle both frontend and backend domains
- Add method to delete subdomain for specific domain type

**Admin Panel** (`tenants/admin.py`):

- Add delete action to TenantAdmin that uses the same logic

##
##
### 6. Manager-Specific Categories

**Models** (`sales/models.py` - tenant schema):

- Create `TenantCategory` model with fields: `name` (CharField), `description` (TextField, optional), `business_category` (ForeignKey to BusinessCategory, optional, null=True), `tenant` (not needed - already in tenant schema), `is_active` (BooleanField)

**API Endpoints** (`sales/views.py`, `sales/urls.py`):

- `GET /seller/categories/` - List categories for current tenant (Manager)
- `POST /seller/categories/` - Create new category (Manager)
- `GET /seller/categories/<id>/` - Get category details
- `PUT/PATCH /seller/categories/<id>/` - Update category (Manager)
- `DELETE /seller/categories/<id>/` - Delete category (Manager)
- `GET /seller/business-categories/` - List available business categories to use as templates (Manager)

**Serializers** (`sales/serializers.py`):

- Create `TenantCategorySerializer`
- Create `BusinessCategoryReadSerializer` for listing business categories

**Update Product Model** (`sales/models.py`):

- Change `category` from CharField with choices to ForeignKey to TenantCategory
- Create migration for this change
- Data migration to create TenantCategory from existing product categories

**Permissions**:

- Use `IsManager` permission class for category endpoints

##
##
### 7. Tenant Data Backup

**Views** (`tenants/views.py`):

- Create `TenantBackupView` (APIView)
- Endpoint: `GET /ten/tenants/<id>/backup/` (SaaS admin) and `GET /seller/backup/` (Manager)
- Steps:

1. Verify permissions (IsAdminUser for SaaS admin, IsManager for manager)
2. Get tenant (for SaaS admin from ID, for Manager from request.tenant)
3. Use `pg_dump` or Django's connection to export schema
4. Generate SQL file with tenant name: `{tenant_name}_{timestamp}.sql`
5. Return file as downloadable response with `Content-Disposition: attachment`

**Implementation Options**:

- Use `subprocess` to call `pg_dump` directly (requires pg_dump in PATH)
- Or use Django's `connection` to generate SQL manually
- Prefer pg_dump for reliability

**URLs** (`tenants/urls.py`, `sales/urls.py`):

- Add backup endpoint to tenant URLs
- Add backup endpoint to sales URLs for manager access

**Permissions**:

- SaaS admin: `IsAdminUser`
- Manager: `IsManager` (tenant-scoped)

### 8. Request Monitoring System

**Overview**:
Create a comprehensive monitoring system to track all HTTP requests from both tenants and SaaS admin. This system will log request metadata, response times, user information, and provide analytics capabilities.

**Architecture**:
- Monitoring models will be in the `app` directory (tenant schema)
- SaaS admin requests will be logged in the public schema
- Tenant requests will be logged in their respective tenant schemas
- Use middleware to intercept and log all requests

**Models** (`app/models.py`):

- Create `RequestLog` model with fields:
  - `method` (CharField) - HTTP method (GET, POST, etc.)
  - `path` (CharField) - Request path/URL
  - `query_params` (JSONField, optional) - Query parameters
  - `status_code` (IntegerField) - HTTP response status code
  - `response_time_ms` (FloatField) - Response time in milliseconds
  - `ip_address` (GenericIPAddressField) - Client IP address
  - `user_agent` (TextField, optional) - User agent string
  - `user` (ForeignKey to User, null=True) - Authenticated user (if any)
  - `user_type` (CharField, choices) - 'saas_admin', 'tenant_user', 'anonymous'
  - `tenant` (ForeignKey to Tenant, null=True) - Associated tenant (for SaaS admin requests viewing tenant data)
  - `request_body` (JSONField, optional) - Request body (for POST/PUT/PATCH, truncated if too large)
  - `response_body_size` (IntegerField, optional) - Size of response body in bytes
  - `error_message` (TextField, optional) - Error message if request failed
  - `created_at` (DateTimeField, auto_now_add) - Timestamp
  - `is_error` (BooleanField) - Whether request resulted in error (4xx/5xx)

**Middleware** (`app/middleware.py`):

- Create `RequestMonitoringMiddleware` class
- Intercept requests in `process_request()` to capture start time
- Intercept responses in `process_response()` to log request details
- Handle exceptions in `process_exception()` to log errors
- Steps:
  1. Capture request start time
  2. Extract request metadata (method, path, IP, user agent, user, tenant)
  3. Store request body (for non-GET requests, limit size to prevent storage issues)
  4. After response, calculate response time
  5. Log to database (use async logging or background task if needed for performance)
  6. Handle errors gracefully (don't break request flow if logging fails)

**API Endpoints** (`app/views.py`, `app/urls.py`):

**SaaS Admin Endpoints** (public schema):
- `GET /ten/request-logs/` - List all request logs across all tenants (SaaS admin)
  - Query params: `tenant_id`, `user_type`, `status_code`, `method`, `date_from`, `date_to`, `is_error`
  - Support pagination and filtering
- `GET /ten/request-logs/<id>/` - Get specific request log details
- `GET /ten/request-logs/stats/` - Get aggregated statistics
  - Total requests, error rate, average response time, requests per tenant, top endpoints, etc.
- `GET /ten/request-logs/export/` - Export logs to CSV/JSON (SaaS admin)

**Manager Endpoints** (tenant schema):
- `GET /seller/request-logs/` - List request logs for current tenant (Manager)
  - Query params: `status_code`, `method`, `date_from`, `date_to`, `is_error`, `user`
  - Support pagination and filtering
- `GET /seller/request-logs/<id>/` - Get specific request log details
- `GET /seller/request-logs/stats/` - Get aggregated statistics for tenant
  - Total requests, error rate, average response time, top endpoints, requests by user, etc.

**Serializers** (`app/serializers.py`):

- Create `RequestLogSerializer` for listing and detail views
- Create `RequestLogStatsSerializer` for statistics endpoint
- Include nested user and tenant information

**Admin** (`app/admin.py`):

- Register `RequestLog` model in Django admin
- Add filters: tenant, user_type, status_code, method, is_error, created_at
- Add search: path, IP address, user email
- Add date hierarchy by created_at
- Add actions: export selected logs, delete old logs

**Performance Considerations**:

- Use database indexes on frequently queried fields: `created_at`, `tenant_id`, `user_id`, `status_code`, `method`
- Consider using async logging or Celery tasks for high-traffic scenarios
- Implement log retention policy (auto-delete logs older than X days)
- Limit request/response body size to prevent database bloat
- Add database connection pooling for high-volume logging

**Settings** (`backend/settings.py`):

- Add `REQUEST_MONITORING_ENABLED` setting (default: True)
- Add `REQUEST_LOG_RETENTION_DAYS` setting (default: 90)
- Add `REQUEST_BODY_MAX_SIZE` setting (default: 10000 characters)
- Add `RESPONSE_BODY_LOG_SIZE` setting (default: False - don't log response bodies, only size)

**Middleware Registration** (`backend/settings.py`):

- Add `app.middleware.RequestMonitoringMiddleware` to `MIDDLEWARE` list
- Place after `AuthenticationMiddleware` to have access to user information
- Place before view middleware to capture all requests

**Migrations**:

- `app/migrations/XXXX_add_request_log_model.py` - Create RequestLog model
- `app/migrations/XXXX_add_request_log_indexes.py` - Add database indexes for performance

**URLs** (`app/urls.py`):

- Add SaaS admin endpoints: `/ten/request-logs/`, `/ten/request-logs/<id>/`, `/ten/request-logs/stats/`, `/ten/request-logs/export/`
- Add manager endpoints: `/seller/request-logs/`, `/seller/request-logs/<id>/`, `/seller/request-logs/stats/`

**Permissions**:

- SaaS admin endpoints: `IsAdminUser` (from custom_auth)
- Manager endpoints: `IsManager` (tenant-scoped)

**Management Commands** (`app/management/commands/`):

- `cleanup_old_logs.py` - Command to delete logs older than retention period
- `export_logs.py` - Command to export logs to CSV/JSON file

## File Changes Summary

### New Files

- `app/middleware.py` - Request monitoring middleware
- `app/serializers.py` - Request log serializers
- `app/management/commands/cleanup_old_logs.py` - Log cleanup command
- `app/management/commands/export_logs.py` - Log export command

### Modified Files

1. `tenants/models.py` - Add Currency, MeasureUnit, BusinessCategory models; update Tenant model
2. `tenants/views.py` - Add currency/measure-unit/business-category views; enhance tenant deletion; add backup view
3. `tenants/serializers.py` - Add serializers for new models; update TenantSerializer
4. `tenants/urls.py` - Add new URL patterns
5. `tenants/admin.py` - Register new models
6. `tenants/dns_manager.py` - Enhance DNS deletion for both domains
7. `sales/models.py` - Add PaymentMethod and TenantCategory models; update Order, Invoice, Voucher, and Product models
8. `sales/views.py` - Add payment method and category management views; add backup view
9. `sales/serializers.py` - Add payment method and category serializers
10. `sales/urls.py` - Add payment method, category, and backup endpoints
11. `sales/admin.py` - Register PaymentMethod and TenantCategory models
12. `customer/models.py` - Update Invoice model to use ForeignKey to PaymentMethod
13. `app/models.py` - Add RequestLog model
14. `app/views.py` - Add request log views and statistics endpoints
15. `app/urls.py` - Add request log URL patterns
16. `app/admin.py` - Register RequestLog model with filters and actions
17. `backend/settings.py` - Add monitoring settings and register middleware

### Migrations

1. `tenants/migrations/XXXX_add_currency_model.py`
2. `tenants/migrations/XXXX_update_tenant_currency_to_fk.py`
3. `sales/migrations/XXXX_add_payment_method_model.py`
4. `sales/migrations/XXXX_create_initial_payment_methods.py` (data migration)
5. `sales/migrations/XXXX_update_order_payment_type_to_fk.py`
6. `sales/migrations/XXXX_update_invoice_payment_method_to_fk.py`
7. `sales/migrations/XXXX_update_voucher_payment_method_to_fk.py`
8. `customer/migrations/XXXX_update_invoice_payment_method_to_fk.py`
9. `tenants/migrations/XXXX_add_measure_unit_model.py`
10. `tenants/migrations/XXXX_add_business_category_model.py`
11. `sales/migrations/XXXX_add_tenant_category_model.py`
12. `sales/migrations/XXXX_update_product_category_to_fk.py`
13. `sales/migrations/XXXX_update_product_unit_type_to_fk.py`
14. `app/migrations/XXXX_add_request_log_model.py`
15. `app/migrations/XXXX_add_request_log_indexes.py`

## Testing Considerations

1. Test currency selection during tenant creation
2. Test payment method creation and management from admin panel
3. Test payment method assignment to orders, invoices, and vouchers
4. Test payment method deactivation doesn't break existing records
5. Test payment method display order functionality
6. Test measure unit assignment to products
7. Test business category creation and listing
8. Test tenant deletion removes both DNS records
9. Test manager can create categories based on business categories
10. Test backup generation and download for both SaaS admin and Manager
11. Verify permissions for all new endpoints
12. Test request logging captures all request types (GET, POST, PUT, DELETE, etc.)
13. Test request logging for both tenant and SaaS admin requests
14. Test statistics endpoints return accurate aggregated data
15. Test log filtering and pagination
16. Test log export functionality
17. Test middleware doesn't break request flow on errors
18. Test log retention and cleanup commands
19. Verify performance impact of logging (response time overhead)
20. Test payment method code uniqueness within tenant scope

## Dependencies

- No new Python packages required
- `pg_dump` utility should be available in system PATH for backup functionality (or use Django's connection methods)
- Optional: Consider `django-celery` for async log writing in high-traffic scenarios