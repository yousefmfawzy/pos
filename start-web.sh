#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting pos Backend..."

# Force production environment if not set
export ENVIRONMENT=${ENVIRONMENT:-production}
echo "🔧 Environment: $ENVIRONMENT"

# Fix migration history by directly inserting into django_migrations table
echo "🔧 Fixing migration history..."
python << 'EOF'
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from django.db import connection

with connection.cursor() as cursor:
    # Check if manager.0003 is already recorded
    cursor.execute("""
        SELECT COUNT(*) FROM django_migrations 
        WHERE app = 'manager' AND name = '0003_remove_tenantcategory_business_category_id_and_more'
    """)
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO django_migrations (app, name, applied) 
            VALUES ('manager', '0003_remove_tenantcategory_business_category_id_and_more', NOW())
        """)
        print("✓ Marked manager.0003 as applied")
    
    # Check if manager.0004 is already recorded
    cursor.execute("""
        SELECT COUNT(*) FROM django_migrations 
        WHERE app = 'manager' AND name = '0004_remove_tenantcategory_business_category_id_and_more'
    """)
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO django_migrations (app, name, applied) 
            VALUES ('manager', '0004_remove_tenantcategory_business_category_id_and_more', NOW())
        """)
        print("✓ Marked manager.0004 as applied")

connection.close()
EOF

# Run complete project setup
echo "📦 Running project setup..."
python manage.py setup_project --skip-static || {
    echo "❌ Project setup failed!"
    exit 1
}

# Run shared migrations first
echo "📊 Running shared migrations..."
python manage.py migrate_schemas --shared || {
    echo "❌ Shared migrations failed!"
    exit 1
}

echo "📊 Running tenant migrations..."
python manage.py migrate_schemas || {
    echo "❌ Tenant migrations failed!"
    exit 1
}

# Collect static files (tolerate missing static files)
echo "📁 Collecting static files..."
python manage.py collectstatic --noinput || true

# Get port from environment or default to 8080
PORT=${PORT:-8080}
echo "🌐 Starting server on port $PORT..."

# Start Django server
echo "🔧 Starting Django server..."
exec python manage.py runserver 0.0.0.0:${PORT}