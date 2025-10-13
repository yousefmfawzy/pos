#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting pos Backend..."

# Force production environment if not set
export ENVIRONMENT=${ENVIRONMENT:-production}
echo "🔧 Environment: $ENVIRONMENT"

# Run tenant migrations for multi-tenant setup
echo "📊 Running shared migrations..."
python manage.py migrate_schemas --shared

echo "📊 Running tenant migrations..."
python manage.py migrate_schemas

# Collect static files (tolerate missing static files)
echo "📁 Collecting static files..."
python manage.py collectstatic --noinput || true

# Get port from environment or default to 8080
PORT=${PORT:-8080}
echo "🌐 Starting server on port $PORT..."

# Start Django server
echo "🔧 Starting Django server..."
exec python manage.py runserver 0.0.0.0:${PORT}