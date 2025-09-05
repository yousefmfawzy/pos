#!/bin/bash

# Run migrations
echo "Running shared migrations..."
python manage.py migrate_schemas --shared

echo "Running tenant migrations..."
python manage.py migrate_schemas

# Start the application
echo "Starting application..."
exec gunicorn backend.wsgi:application --bind 0.0.0.0:$PORT
