> Historical: the App Platform setup used before the project became a code showcase. Not current.

# Dual Domain Subdomain Setup

## Overview
When you create a tenant, the system now automatically creates subdomains on **BOTH** domains:

1. **Frontend Domain**: `tenant.almohasseb.com` → Points to your frontend host
2. **Backend Domain**: `tenant.posback.shop` → Points to your backend API

## What Was Changed

### 1. Tenant Serializer (`tenants/serializers.py`)
The `create()` method now:
- Creates Domain records for both frontend and backend domains
- Creates DNS CNAME records for both domains via Hostinger API
- Sets backend domain as primary (`is_primary=True`)
- Logs all creation steps for debugging

### 2. Management Command (`create_subdomain.py`)
Updated to create subdomains on both domains when run manually.

## Configuration Required

### Environment Variables

```bash
# Backend domain configuration
BASE_DOMAIN=posback.shop
CNAME_TARGET_HOST=seahorse-app-jeclw.ondigitalocean.app

# Frontend domain configuration
FRONTEND_DOMAIN=almohasseb.com
CNAME_TARGET_FRONTEND=your-new-frontend-host.app

# Hostinger DNS API
HOSTINGER_API_KEY=your_api_key_here
```

## How It Works

When creating a tenant with `arabic_name: "شركة المحاسب"`:

1. **Subdomain Generation**: `almohasseb` (auto-generated from Arabic name)
2. **Database Records Created**:
   - Domain: `almohasseb.almohasseb.com` (Frontend, `is_primary=False`)
   - Domain: `almohasseb.posback.shop` (Backend, `is_primary=True`)
3. **DNS CNAME Records Created**:
   - `almohasseb.almohasseb.com` → `your-frontend-host.app`
   - `almohasseb.posback.shop` → `seahorse-app-jeclw.ondigitalocean.app`

## Testing

### 1. Create a Tenant via API
```bash
POST /ten/tenants/
{
  "arabic_name": "شركة التجربة",
  "Commercial_Record": 123456789,
  "Subscription_Price": "99.99",
  "subdomain_auto_generated": true,
  "on_trial": true
}
```

### 2. Check the Response
You should see the tenant created with a subdomain like `tajrba`.

### 3. Verify Domain Records
```bash
# Run this Django shell command
python manage.py shell
>>> from tenants.models import Domain, Tenant
>>> tenant = Tenant.objects.latest('id')
>>> Domain.objects.filter(tenant=tenant)
# Should show 2 domains: one for frontend, one for backend
```

### 4. Check DNS Records
Visit your Hostinger DNS management panel:
- Should see `tajrba.almohasseb.com` CNAME → frontend host
- Should see `tajrba.posback.shop` CNAME → backend host

### 5. Test the Subdomains
Wait a few minutes for DNS propagation, then:
```bash
# Check DNS resolution
nslookup tajrba.almohasseb.com
nslookup tajrba.posback.shop
```

## Manual Creation via Management Command

```bash
# Create subdomains for a specific tenant (creates on both domains)
python manage.py create_subdomain --tenant-id 1

# List tenants without subdomains
python manage.py create_subdomain --list-tenants

# Create with custom subdomain name
python manage.py create_subdomain --tenant-id 1 --subdomain mycustom
```

## Troubleshooting

### DNS Records Not Created
- Check `HOSTINGER_API_KEY` is set correctly
- Check Django logs for DNS errors
- Verify API key has permissions for both domains

### Subdomains Not Resolving
- Wait 5-10 minutes for DNS propagation
- Check Hostinger DNS panel manually
- Verify CNAME targets are correct

### Database Has Domain but No DNS
Run this to sync:
```bash
python manage.py manage_subdomains fix-all
```

## Updating Frontend Host

When you deploy to a new frontend host, update:

```bash
# In your .env or production environment
CNAME_TARGET_FRONTEND=new-frontend-host.netlify.app
```

Then redeploy your backend. Future tenant creations will use the new host.

For existing tenants, you'll need to manually update DNS records in Hostinger or run a migration script.

## Architecture

```
Tenant Creation
    ↓
Generate Subdomain (e.g., "almohasseb")
    ↓
Create Two Domain Records:
    ├─→ almohasseb.almohasseb.com (Frontend)
    │   └─→ CNAME → frontend-host.app
    └─→ almohasseb.posback.shop (Backend)
        └─→ CNAME → backend-host.digitalocean.app
```

## Notes

- **Primary Domain**: Backend domain is set as primary for Django Tenants routing
- **DNS Manager**: Uses Hostinger API (falls back gracefully if API key missing)
- **Subdomain Validation**: Ensures unique, valid subdomain format
- **Auto-Generation**: Creates subdomain from Arabic tenant name automatically

