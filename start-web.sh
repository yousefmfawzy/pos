#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting pos Backend..."

# Force production environment if not set
export ENVIRONMENT=${ENVIRONMENT:-production}
echo "🔧 Environment: $ENVIRONMENT"

# Run complete project setup
echo "📦 Running project setup..."
python manage.py setup_project --skip-static || {
    echo "❌ Project setup failed!"
    exit 1
}

# Fix migration history before running migrations
echo "🔧 Fixing migration history..."
python manage.py migrate manager 0003 --fake --run-syncdb 2>/dev/null || true
python manage.py migrate manager 0004 --fake --run-syncdb 2>/dev/null || true

# Run shared migrations first (creates Currency table in public schema)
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