# Multi-tenant POS backend

Django REST Framework backend for a multi-tenant point-of-sale SaaS. Each client business is a
tenant with its own PostgreSQL schema; a SaaS admin layer in the shared schema creates and manages
tenants. This repository is the public version of a system a client uses commercially. Secrets and
deployment-specific values are not part of it.

## My role

Team project. I worked as a backend developer; my part was the product, sales, purchasing and
returns REST APIs (the `sales/` app). The rest of the codebase was built together with the team.

## What it does

**SaaS admin (shared `public` schema)**
- SaaS admin users (`custom_auth.SaasUser`, the `AUTH_USER_MODEL`) with JWT login and logout
- Tenants, tenant domains, currencies, measure units, business categories and client records
- Creating a tenant creates its schema and domain records, and can create a DNS CNAME record
  through the configured Hostinger integration (see [SUBDOMAIN_SETUP.md](SUBDOMAIN_SETUP.md)).
  Confirm DNS separately before sending traffic to a new tenant.

**Tenant APIs (one schema per tenant)**
- Tenant users with roles `Manager`, `Seller`, `kitchen`, `Delivery`, and branches
- Products (categories, subcategories, units, barcodes, stock levels, suppliers)
- Sales orders with stock checks, receipts, payment methods, vouchers
- Purchasing: suppliers, purchase orders, supplier invoices
- Returns: supplier and customer return APIs
- Customers, customer invoices and returns; manager-defined categories

A separate React admin dashboard (not in this repository) uses the SaaS admin and tenant
management endpoints.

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
- `tenants.middleware.DebugTenantMiddleware` (a subclass of django-tenants' `TenantMainMiddleware`)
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
| tenant | `/seller/` | products, orders, receipts, suppliers, purchase orders (`purchasess/`), supplier invoices, returns, vouchers, payment methods (`currency/`) |
| tenant | `/customer/` | customers, customer invoices, customer returns |
| tenant | `/manager/` | categories, subcategories, business categories |
| both | `/api/health/` | health check |

Postman collections for these flows are in `postman/`. The environment files hold empty token
values; fill them after logging in.

## Run locally

Requirements: Python 3.11 and PostgreSQL (django-tenants does not support other databases).

1. Create a virtual environment and install the pinned requirements:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

2. Copy `.env.example` to `.env.local` and set `SECRET_KEY` and the `DB_*` values for a local
   database. Leave `HOSTINGER_API_KEY` and `CLOUDFLARE_API_TOKEN` empty so no DNS records are
   created. If you want the sample tenant below, also add `ymy.localhost` to `ALLOWED_HOSTS`.
   `ENVIRONMENT=development` (the default) loads `.env.local`.

3. Create the database and run the setup command (shared and tenant migrations, default
   currencies, the public tenant, localhost domains, collectstatic):

```bash
createdb pos                    # use the name you set in DB_NAME
python manage.py setup_project
```

4. Optional sample data: `python setup_tenant.py` creates a tenant `ymy`, a SaaS admin and two
   tenant users with development-only passwords. Tenant APIs are chosen by the `Host` header, so
   give the tenant a local domain:

```bash
python manage.py shell -c "from tenants.models import Tenant, Domain; Domain.objects.get_or_create(domain='ymy.localhost', tenant=Tenant.objects.get(schema_name='ymy'), defaults={'is_primary': False})"
```

5. Start the server, then in a second terminal call the health endpoint for the public schema and
   for the sample tenant:

```bash
python manage.py runserver
curl http://127.0.0.1:8000/api/health/
curl -H "Host: ymy.localhost" http://127.0.0.1:8000/api/health/
```

## Tests

```bash
python manage.py test sales tenantusers customer
```

The `sales` and `tenantusers` tests use django-tenants' `TenantTestCase`, so they need PostgreSQL
and a database user that can create databases. Coverage is limited; see
[Documents/KNOWN_ISSUES.md](Documents/KNOWN_ISSUES.md).

## Deployment

This repository is a code showcase; it is not deployed anywhere now. It used to run on DigitalOcean
App Platform with the Python buildpack (there is no Dockerfile), and `app.yaml` is that app spec:

- build: `pip install -r requirements.txt`; run: `bash start-web.sh` on port 8080
- routes for the backend domain and its wildcard subdomains (one per tenant)
- `deploy_on_push: false`, so deployments are started manually
- secrets (`SECRET_KEY`, `DATABASE_URL` or `DB_*`, `HOSTINGER_API_KEY`) are set in App Platform,
  not in git

`start-web.sh` runs `setup_project --skip-static` and `migrate_schemas` with retries, then
`collectstatic`, then starts Django with `manage.py runserver 0.0.0.0:$PORT`. The `Procfile` runs the
same script.

## More

- [SUBDOMAIN_SETUP.md](SUBDOMAIN_SETUP.md): tenant subdomain and DNS automation
- [Documents/ERD.html](Documents/ERD.html): entity-relationship diagram (snapshot; may lag the
  latest migrations)
- [Documents/KNOWN_ISSUES.md](Documents/KNOWN_ISSUES.md): open issues
