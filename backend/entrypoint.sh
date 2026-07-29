#!/bin/sh
set -e

echo "Running migrations..."
python manage.py migrate --noinput

echo "Initializing admin user..."
python manage.py init_admin

echo "Starting gunicorn..."
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
