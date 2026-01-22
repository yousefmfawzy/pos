#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting pos Backend..."

# Force production environment if not set
export ENVIRONMENT=${ENVIRONMENT:-production}
echo "🔧 Environment: $ENVIRONMENT"

# Fix migration history by removing and re-adding manager migrations in correct order
echo "🔧 Fixing migration history..."
python << 'EOF'
import os
import django
from datetime import datetime, timedelta
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from django.db import connection

with connection.cursor() as cursor:
    # Remove all manager migrations except 0001_initial (keep the base)
    cursor.execute("""
        DELETE FROM django_migrations 
        WHERE app = 'manager' 
        AND name != '0001_initial'
    """)
    print("✓ Cleaned up manager migrations (kept 0001_initial)")
    
    # Get the applied time of 0001_initial to use as base
    cursor.execute("""
        SELECT applied FROM django_migrations 
        WHERE app = 'manager' AND name = '0001_initial'
    """)
    result = cursor.fetchone()
    base_time = result[0] if result else datetime.now()
    
    # Add migrations in correct order with sequential timestamps
    migrations = [
        '0002_remove_tenantcategory_business_category_id_and_more',
        '0003_remove_tenantcategory_business_category_id_and_more',
        '0004_remove_tenantcategory_business_category_id_and_more',
    ]
    
    for i, migration_name in enumerate(migrations):
        applied_time = base_time + timedelta(seconds=i + 1)
        cursor.execute("""
            INSERT INTO django_migrations (app, name, applied) 
            VALUES ('manager', %s, %s)
        """, [migration_name, applied_time])
        print(f"✓ Added manager.{migration_name}")
    
    print("✓ Migration history fixed in correct order")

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