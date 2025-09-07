#!/bin/bash

# Strict mode for error handling
set -eu
set -o pipefail

echo "🚀 Starting WhatsApp Sales Chat Backend..."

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
if [ -f "core/asgi.py" ]; then
    echo "⚡ Starting ASGI server (Daphne) with WebSocket support..."
    exec daphne -b 0.0.0.0 -p "${PORT:-8080}" core.asgi:application
else
    echo "🔧 Starting WSGI server (Gunicorn)..."
    exec gunicorn -b 0.0.0.0:"${PORT:-8080}" core.wsgi:application
fi
