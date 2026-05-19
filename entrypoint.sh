#!/bin/sh
set -e

mkdir -p /app/media /app/staticfiles

if [ "$DJANGO_DB_ENGINE" = "django.db.backends.postgresql" ]; then
  echo "Waiting for PostgreSQL at $DJANGO_DB_HOST:$DJANGO_DB_PORT..."
  python - <<'PY'
import os
import socket
import time

host = os.environ.get("DJANGO_DB_HOST", "db")
port = int(os.environ.get("DJANGO_DB_PORT", "5432"))

for _ in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            print("PostgreSQL is reachable.")
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("PostgreSQL did not become available in time.")
PY
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec gunicorn payrollsuite.wsgi:application --bind 0.0.0.0:8000
