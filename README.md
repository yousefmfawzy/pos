# POS SaaS Management System

Backend-focused SaaS POS management system built with Django and Django REST Framework. The backend provides APIs for tenant management, authentication, products, sales, customers, suppliers, invoices, returns, and dashboard workflows consumed by a React dashboard.

This was a team project. My role was **Backend Developer**, focused on Django API development, backend business logic, data workflows, and integration support for the React dashboard.

## Problem

Restaurants, cafes, and retail businesses need a central system to manage products, sales, customers, suppliers, users, branches, and POS operations from one dashboard. This project supports those workflows through a multi-tenant backend API that separates tenant data and exposes REST endpoints for management and sales operations.

## Role

- Backend Developer working with a team.
- Worked on Django REST Framework APIs for POS and management workflows.
- Supported product, customer, supplier, sales, invoice, purchase, and return data flows.
- Connected backend APIs with the React dashboard used by the team.
- Worked on backend logic, serializers, models, permissions, and tenant-aware workflows.

## Tech Stack

- Python 3.11.13
- Django 5.2.3
- Django REST Framework
- PostgreSQL with `psycopg2`
- `django-tenants` for multi-tenant schemas
- JWT authentication with `djangorestframework_simplejwt`
- Custom tenant-aware JWT authentication
- CORS support with `django-cors-headers`
- Static file serving with WhiteNoise
- Daphne ASGI server dependency
- React dashboard
- Postman collections for API testing
- Git / GitHub
- Docker: TODO: confirm Dockerfile/docker-compose setup

## Backend Features

- Multi-tenant SaaS backend using `django-tenants`, tenant schemas, tenant domains, subdomains, tenant middleware, and schema migration commands.
- SaaS admin authentication and account management using a custom Django user model and JWT token flow.
- Tenant user authentication with login, token refresh, custom tenant JWT authentication, roles, branches, and role/module-based permissions.
- Product management APIs for product details, categories, subcategories, suppliers, stock-related fields, units, barcodes, and product status.
- Sales and POS workflow APIs for orders, order items, receipts, payment methods, customer returns, supplier returns, vouchers, purchase orders, and invoices.
- Customer workflow APIs for customer records, customer invoices, invoice items, and returns.
- Manager workflow APIs for tenant categories, subcategories, and business category references.
- Tenant management APIs for tenants, domains, clients, currencies, measure units, and subdomain lookup.
- Django admin support for major backend models.
- Health check and tenant debug endpoints for backend/runtime visibility.
- Postman collections included for SaaS admin, manager/users, seller, supplier, and customer API workflows.

## Project Structure

```txt
pos-backend/
|-- backend/          # Django project settings, URLs, ASGI/WSGI configuration
|-- tenants/          # Shared SaaS tenant, domain, currency, client, and unit models/APIs
|-- custom_auth/      # SaaS admin user model, authentication, and admin APIs
|-- tenantusers/      # Tenant users, branches, tenant auth, roles, and permissions
|-- sales/            # Products, suppliers, orders, receipts, invoices, purchases, vouchers, returns
|-- customer/         # Customer records, customer invoices, invoice items, and returns
|-- manager/          # Tenant categories, subcategories, and business category references
|-- app/              # Health check and tenant debug endpoints
|-- postman/          # Postman API collections and environments
|-- manage.py         # Django management entry point
|-- requirements.txt  # Python dependencies
|-- app.yaml          # App platform configuration
|-- Procfile          # Process command for web runtime
|-- start-web.sh      # Startup script for setup, migrations, static files, and server
`-- README.md
```

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/yousefmfawzy/pos.git
cd pos/pos-backend
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env.local` file or provide equivalent environment variables:

```env
ENVIRONMENT=development
DEBUG=True
SECRET_KEY=TODO_REPLACE_WITH_LOCAL_SECRET_KEY
DB_NAME=pos
DB_USER=postgres
DB_PASSWORD=TODO_REPLACE_WITH_LOCAL_PASSWORD
DB_HOST=localhost
DB_PORT=5432
BASE_DOMAIN=localhost
ALLOWED_HOSTS=localhost,127.0.0.1
```

### 5. Prepare PostgreSQL

Create a local PostgreSQL database matching `DB_NAME`:

```sql
CREATE DATABASE pos;
```

### 6. Run project setup and migrations

The project uses `django-tenants`, so tenant-aware migration commands are used.

```bash
python manage.py makemigrations_all
python manage.py migrate_schemas --shared
python manage.py migrate_schemas
python manage.py setup_project --skip-migrations
```

The repository also includes a project setup command:

```bash
python manage.py setup_project
```

### 7. Run the development server

```bash
python manage.py runserver
```

Default local API URL:

```txt
http://127.0.0.1:8000/
```

## API Testing

Postman collections are available in `postman/`:

- `saas admin level.postman_collection.json`
- `users(manager).postman_collection.json`
- `seller.postman_collection.json`
- `supplier.postman_collection.json`
- `customer.postman_collection.json`
- `development.postman_environment.json`
- `production.postman_environment.json`

These collections document and test backend workflows across SaaS admin, tenant users, sales, suppliers, and customers.

## Notes

- This README focuses on backend work and API proof for a Django Backend Developer profile.
- The React dashboard exists as an API consumer, but the main focus of this repository is the Django backend.
- The live dashboard is not shared publicly.
- Docker support is marked as TODO because no `Dockerfile`, `docker-compose.yml`, or `.dockerignore` was found during repository inspection.
- Deployment details should be confirmed before being presented publicly.
