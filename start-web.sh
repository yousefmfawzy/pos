#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting pos Backend..."

# Force production environment if not set
export ENVIRONMENT=${ENVIRONMENT:-production}
echo "🔧 Environment: $ENVIRONMENT"

# Run database migrations (idempotent)
echo "📊 Running database migrations..."
python manage.py migrate --noinput

# Collect static files (tolerate missing static files)
echo "📁 Collecting static files..."
python manage.py collectstatic --noinput || true

# Get port from environment or default to 8080
PORT=${PORT:-8080}
echo "🌐 Starting server on port $PORT..."

# Check if ASGI application exists and start appropriate server
if [ -f "backend/asgi.py" ]; then
    echo "⚡ Starting ASGI server (Daphne) with WebSocket support..."
    exec daphne -b 0.0.0.0 -p "${PORT:-8080}" backend.asgi:application
else
    echo "🔧 Starting WSGI server (Gunicorn)..."
    exec gunicorn -b 0.0.0.0:"${PORT:-8080}" backend.wsgi:application
fi
