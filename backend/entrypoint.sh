#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py createcachetable
python manage.py init_storage
if [ "$SEED_DEMO_DATA" = "true" ]; then
  python manage.py seed_demo
fi

exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 60 --access-logfile -
