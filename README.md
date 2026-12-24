# Multi-tenant POS backend

[![Tests](https://github.com/yousefmfawzy/pos/actions/workflows/tests.yml/badge.svg)](https://github.com/yousefmfawzy/pos/actions/workflows/tests.yml)

Django REST Framework backend for a multi-tenant point-of-sale SaaS. Each client business is a
tenant with its own PostgreSQL schema; a SaaS admin layer in the shared schema creates and manages
tenants. This repository is the public version of a system a client uses commercially. It contains no
secrets. Host names in the code are `example.com` placeholders; notes from an old deployment are in
[Documents/deployment-history](Documents/deployment-history).

## My role

Team project. I worked as a backend developer; my part was the product, sales, purchasing and
returns REST APIs (the `sales/` app). The rest of the codebase was built together with the team.

Good places to start reading:

- [sales/serializers.py](sales/serializers.py): orders that lock their products, so parallel sales
  cannot oversell ([test with two sales of the last item](sales/test_parallel_sales.py))
- [tenantusers/authentication.py](tenantusers/authentication.py): JWTs that only work in the tenant
  that issued them
- [sales/tests.py](sales/tests.py): regression tests for stock, returns, permissions and reports
- [sales/test_records.py](sales/test_records.py): tests for cancelled orders, records that
  cannot be deleted, and invoice totals
- [demo/walkthrough.py](demo/walkthrough.py): demo script that sells stock, rejects overselling,
  cancels the sale, and checks the report

## What it does

**SaaS admin (shared `public` schema)**
- SaaS admin users (`custom_auth.SaasUser`, the `AUTH_USER_MODEL`) with JWT login and logout
- Tenants, tenant domains, currencies, measure units, business categories and client records
- Creating a tenant creates its schema and domain records, and can create a DNS CNAME record
  through the configured Hostinger integration (see [Documents/deployment-history/SUBDOMAIN_SETUP.md](Documents/deployment-history/SUBDOMAIN_SETUP.md)).
  Confirm DNS separately before sending traffic to a new tenant.

**Tenant APIs (one schema per tenant)**
- Tenant users with roles `Manager`, `Seller`, `kitchen`, `Delivery`, and branches
- Products (categories, subcategories, units, barcodes, stock levels, suppliers)
- Sales orders with stock checks, receipts, payment methods, vouchers. Orders cannot be deleted:
  cancelling one returns its stock and keeps the record.
- Products, customers, sellers, suppliers, purchases and supplier invoices that other records use
  cannot be deleted
- Purchasing: suppliers, purchase orders, supplier invoices with totals calculated by the server
- Returns: supplier and customer return APIs. A customer return restocks the product, recalculates the
  order, and keeps the order and its invoices. A posted return is fixed: only its reason can be edited.
- Customers, customer invoices with totals calculated by the server, customer returns; manager-defined
  categories

A separate React admin dashboard (not in this repository) uses the SaaS admin and tenant
management endpoints.

## Try it

Copy `.env.example` to `.env`, then start PostgreSQL and the web service:

```bash
docker compose up --build
```

In a second terminal, create the demo shop and run the walkthrough:

```bash
docker compose exec -T web python manage.py seed_demo
docker compose exec -T web python demo/walkthrough.py
```

```text
POST /tenuser/login/  200  role Manager
GET /seller/products/Widget/  200  stock 3
GET /tenuser/tenantusers/  200  manager id 1
GET /seller/reports/summary/  200  orders 0, revenue 0.00
POST /seller/orders/  201  total 20.00 (the request said 0.01)
POST /seller/orders/  400  Not enough stock for Widget
GET /seller/products/Widget/  200  stock 1
GET /seller/reports/summary/  200  orders 1, revenue 20.00
PATCH /seller/orders/1/  200  status cancelled
GET /seller/products/Widget/  200  stock 3
GET /seller/reports/summary/  200  orders 0, revenue 0.00
PATCH /seller/orders/1/  400  A cancelled order cannot be changed.
```

GitHub Actions runs the same steps on every push to `main`.

## Stack

- Python 3.11 (`.python-version`), Django 5.2, Django REST Framework 3.15
- PostgreSQL via `psycopg2`, `django-tenants` 3.8 for schema-per-tenant isolation
- `djangorestframework-simplejwt` 5.5 for JWT authentication
- `django-cors-headers`, WhiteNoise, `python-dotenv`, `dj-database-url`
- Exact versions are pinned in `requirements.txt`

## How tenancy works

- `SHARED_APPS` (public schema): `django_tenants`, Django contrib apps, `corsheaders`,
  `rest_framework`, `rest_framework_simplejwt`, `tenants`, `custom_auth`.
- `TENANT_APPS` (every tenant schema): `app`, `sales`, `kitchen`, `tenantusers`, `customer`,
  `delivery`, `manager`. `kitchen` and `delivery` have no models yet; their roles already exist.
- `TENANT_MODEL = tenants.Tenant`, `TENANT_DOMAIN_MODEL = tenants.Domain`.
- `django_tenants.middleware.main.TenantMainMiddleware`
  reads the `Host` header, finds the matching `Domain`, switches the connection to that tenant's
  schema and routes with `backend/urls_ten.py`. Unknown hosts fall back to the public schema and
  `backend/urls.py`.
- Tenant users log in at `/tenuser/login/`. Login is refused with 403 when the tenant subscription
  has ended and returns a warning shortly before it ends. Each tenant user keeps one stored refresh
  token. Tenant API requests are authenticated by `tenantusers.authentication.TenantJWTAuthentication`,
  which resolves the user inside the current tenant schema.
- `TenantModulePermission` lets Managers and Sellers through and allows `kitchen` / `Delivery`
  users only when that module is enabled in `tenant.modules_enabled`.

## API overview

| Host | Prefix | Purpose |
|---|---|---|
| public | `/api/saas/` | SaaS admin login, profile, admin users, managers, tenant users |
| public | `/ten/` | tenants, domains, currencies, measure units, clients |
| public | `/token/`, `/token/refresh/` | Simple JWT token views |
| tenant | `/tenuser/` | tenant login, token refresh, users, branches |
| tenant | `/seller/` | products, orders, receipts, suppliers, purchase orders (`purchasess/`), supplier invoices, returns, vouchers, payment methods (`currency/`), sales summary report (`reports/summary/`) |
| tenant | `/customer/` | customers, customer invoices, customer returns |
| tenant | `/manager/` | categories, subcategories, business categories |
| both | `/api/health/` | health check |

Postman collections for these flows are in `postman/`. The environment files hold empty token
values; fill them after logging in.

## Running it

This repository is a code showcase and is not deployed anywhere.

### Docker (recommended)

1. `.env` must exist for `docker compose`: copy `.env.example` to `.env` (leave secrets as
   placeholders or local values).
2. Build and start PostgreSQL and the web service:

```bash
docker compose up --build
```

`start-web.sh` runs `setup_project --skip-static` and `migrate_schemas` with retries, collects
static files, and starts Gunicorn (`backend.wsgi:application`). The `Procfile` runs the same
script.

### Plain virtualenv

Requirements: Python 3.11 and PostgreSQL (django-tenants does not support other databases).

1. Create a virtual environment and install the pinned requirements:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

2. Copy `.env.example` to `.env.local` and set `SECRET_KEY` and the `DB_*` values for a local
   database. Leave `HOSTINGER_API_KEY` and `CLOUDFLARE_API_TOKEN` empty so no DNS records are
   created. `ENVIRONMENT=development` (the default) loads `.env.local`.

3. Create the database and run the setup command (shared and tenant migrations, default
   currencies, the public tenant, localhost domains, collectstatic):

```bash
createdb pos                    # use the name you set in DB_NAME
python manage.py setup_project
```

4. Optional demo data: create the `demo` shop (`demo.localhost`), a manager user and one product:

```bash
python manage.py seed_demo
```

5. Start the server, then in a second terminal call the health endpoint and run the walkthrough:

```bash
python manage.py runserver
curl http://127.0.0.1:8000/api/health/
python demo/walkthrough.py
```

The old DigitalOcean App Platform spec ([Documents/deployment-history/app.yaml](Documents/deployment-history/app.yaml))
and subdomain/DNS notes ([Documents/deployment-history/SUBDOMAIN_SETUP.md](Documents/deployment-history/SUBDOMAIN_SETUP.md))
are kept in `Documents/deployment-history/` for reference only.

## Security

- **Tenant-bound JWTs**: tenant access and refresh tokens carry a `tenant_schema` claim and are
  rejected across tenants and on the SaaS admin API.
- **CORS and hosts**: `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CORS_ALLOWED_ORIGIN_REGEXES`, and
  `CSRF_TRUSTED_ORIGINS` come from environment variables with no wildcard (`*` or
  `CORS_ALLOW_ALL_ORIGINS`).
- **Safe defaults**: `DEBUG` defaults to `False`, and starting without `DEBUG=True` requires
  `SECRET_KEY` to be set.
- **Rotated history credentials**: earlier commits in the git history contained credentials that
  have all been rotated, so none of them is valid.

## Tests

```bash
python manage.py test
```

GitHub Actions runs this suite on PostgreSQL 17 for every push to `main`. The `sales`,
`customer`, `tenantusers` and `tenants` tests create a test tenant, so they need PostgreSQL
and a database user that can create databases. Known limits are in
[Documents/KNOWN_ISSUES.md](Documents/KNOWN_ISSUES.md).

## More

- [Documents/deployment-history/app.yaml](Documents/deployment-history/app.yaml): historical App Platform spec (reference only)
- [Documents/deployment-history/SUBDOMAIN_SETUP.md](Documents/deployment-history/SUBDOMAIN_SETUP.md): historical tenant subdomain and DNS automation notes (reference only)
- [Documents/ERD.html](Documents/ERD.html): entity-relationship diagram (snapshot; may lag the
  latest migrations)
- [Documents/KNOWN_ISSUES.md](Documents/KNOWN_ISSUES.md): open issues
