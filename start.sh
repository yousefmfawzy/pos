#!/bin/bash

# Set error handling
set -e

# Debug information
echo "Starting POS application..."
echo "Current directory: $(pwd)"
echo "Python version: $(python --version)"
echo "PORT: $PORT"

# Run migrations
echo "Running shared migrations..."
python manage.py migrate_schemas --shared

echo "Running tenant migrations..."
python manage.py migrate_schemas

# Start the application
echo "Starting Gunicorn server on port $PORT..."
exec gunicorn backend.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120
