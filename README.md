# POS Backend - Windows Setup Guide

Complete setup instructions for running the POS backend on Windows.

## Prerequisites

1. **Python 3.11+** installed
2. **PostgreSQL** installed and running
3. **Git** (optional, for cloning)

## Step 1: Database Setup

1. Open PostgreSQL (psql or pgAdmin)
2. Create a database:

```sql
CREATE DATABASE pos;
```

3. (Optional) Create a user:
```sql
CREATE USER pos_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE pos TO pos_user;
```

## Step 2: Environment Configuration

Create a `.env.local` file in the project root with:

```env
ENVIRONMENT=development
DB_NAME=pos
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432
SECRET_KEY=django-insecure-x&-+4xjyn+j@#guk&)6^pkv*bfy+7^th3j9lz86+xw2hr2((c!
DEBUG=True
BASE_DOMAIN=posback.shop
ALLOWED_HOSTS=localhost,127.0.0.1
```

**Note:** Replace `your_password` with your PostgreSQL password.

## Step 3: Virtual Environment Setup

```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

## Step 4: Project Setup

### Option A: Automated Setup (Recommended)

Run the complete setup command:

```powershell
python manage.py setup_project
```

This command will:
- ✅ Run migrations (shared and tenant)
- ✅ Create default currencies
- ✅ Set up public tenant
- ✅ Create localhost domains

### Option B: Manual Setup

If you prefer manual steps:

```powershell
# 1. Create migrations for all apps
python manage.py makemigrations_all

# 2. Run shared migrations (creates Currency table in public schema)
python manage.py migrate_schemas --shared

# 3. Run tenant migrations
python manage.py migrate_schemas

# 4. Set up public tenant and currencies
python manage.py setup_project --skip-migrations
```

## Step 5: Create Superuser (Optional)

```powershell
python manage.py createsuperuser
```

## Step 6: Run Development Server

```powershell
python manage.py runserver
```

The server will start at: **http://127.0.0.1:8000/**

## Quick Reference Commands

```powershell
# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Create migrations
python manage.py makemigrations_all

# Run migrations
python manage.py migrate_schemas --shared    # Shared apps
python manage.py migrate_schemas             # Tenant apps

# Complete setup (migrations + currencies + public tenant)
python manage.py setup_project

# Run server
python manage.py runserver

# Create superuser
python manage.py createsuperuser

# Run tests
python manage.py test
```

## Troubleshooting

### Database Connection Error
- Verify PostgreSQL is running: `pg_ctl status` or check Services
- Check `.env.local` has correct database credentials
- Test connection: `psql -U postgres -d pos`

### Migration Errors
- Ensure database exists: `CREATE DATABASE pos;`
- Check database user has proper permissions
- Try: `python manage.py migrate_schemas --shared` first

### Currency/Public Tenant Errors
- Run: `python manage.py setup_project --skip-migrations`
- This will create currencies and public tenant without running migrations

### Port Already in Use
- Change port: `python manage.py runserver 8001`
- Or kill the process using port 8000

## Project Structure

- `backend/` - Django project settings
- `tenants/` - Multi-tenant app (shared schema)
- `app/`, `sales/`, `customer/` - Tenant-specific apps
- `.env.local` - Local environment variables (create this)

## Next Steps

1. Access Django admin: http://127.0.0.1:8000/admin
2. Create tenants via API or admin panel
3. Check API documentation in `README2.md`

## Notes

- The project uses `django-tenants` for multi-tenancy
- Migrations must be run with `migrate_schemas` (not regular `migrate`)
- Shared apps run in `public` schema, tenant apps in separate schemas
- Default currencies (USD, SAR, EUR, KWD, AED) are created automatically
