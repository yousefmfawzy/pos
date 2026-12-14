#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting pos Backend..."

# Force production environment if not set
export ENVIRONMENT=${ENVIRONMENT:-production}
echo "🔧 Environment: $ENVIRONMENT"

# Function to cleanup connections before retry
cleanup_connections() {
    echo "🧹 Cleaning up database connections..."
    python -c "from django.db import connection; connection.close()" 2>/dev/null || true
    sleep 2
}

# Retry logic for database operations
retry_setup() {
    local max_attempts=3
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        echo "📦 Running project setup (attempt $attempt/$max_attempts)..."
        if python manage.py setup_project --skip-static; then
            return 0
        fi
        
        if [ $attempt -lt $max_attempts ]; then
            echo "⚠️  Setup failed, retrying in 5 seconds..."
            cleanup_connections
            sleep 5
        fi
        attempt=$((attempt + 1))
    done
    
    echo "❌ Project setup failed after $max_attempts attempts!"
    return 1
}

# Run complete project setup with retry
retry_setup || {
    echo "❌ Project setup failed!"
    exit 1
}

# Cleanup before migrations
cleanup_connections

# Run tenant migrations with retry
retry_migrations() {
    local max_attempts=3
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        echo "📊 Running tenant migrations (attempt $attempt/$max_attempts)..."
        if python manage.py migrate_schemas; then
            return 0
        fi
        
        if [ $attempt -lt $max_attempts ]; then
            echo "⚠️  Migrations failed, retrying in 5 seconds..."
            cleanup_connections
            sleep 5
        fi
        attempt=$((attempt + 1))
    done
    
    echo "❌ Tenant migrations failed after $max_attempts attempts!"
    return 1
}

retry_migrations || {
    echo "❌ Tenant migrations failed!"
    exit 1
}

# Collect static files (tolerate missing static files)
echo "📁 Collecting static files..."
python manage.py collectstatic --noinput || true

# Get port from environment or default to 8080
PORT=${PORT:-8080}
echo "🌐 Starting server on port $PORT..."

# Start Gunicorn server
echo "🔧 Starting Gunicorn server..."
exec gunicorn backend.wsgi:application --bind "0.0.0.0:${PORT}" --workers "${WEB_CONCURRENCY:-2}" --access-logfile - --error-logfile -