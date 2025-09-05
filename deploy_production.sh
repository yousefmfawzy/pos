#!/bin/bash

# Load production environment
export ENVIRONMENT=production
export DEBUG=False

# Load environment variables from .env.production
export $(cat .env.production | grep -v '^#' | xargs)

# Collect static files
python manage.py collectstatic --noinput

# Run migrations for shared apps
python manage.py migrate_schemas --shared

# Run migrations for tenant apps
python manage.py migrate_schemas

echo "Production deployment completed!"
