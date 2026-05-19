# Hostinger Deployment Guide for `msa office`

This project is a Django application named `payrollsuite`.

## Important Hostinger fit

- Hostinger's shared hosting does not support Python/Django deployment.
- Deploy this project on a Hostinger `VPS`, not regular web hosting.
- Prefer a Linux VPS with Ubuntu and, if available, the Django/OpenLiteSpeed template.

Official Hostinger references:

- Python support: https://support.hostinger.com/en/articles/3648030-is-python-supported-at-hostinger
- Django support: https://support.hostinger.com/en/articles/1583678-is-django-supported-at-hostinger

## 1. Upload the project

Upload this whole project to the VPS, for example into:

```bash
/var/www/msa-office
```

Do not rely on the local `db.sqlite3` file for production. Use PostgreSQL.

## 2. Install dependencies

From the project directory:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## 3. Create PostgreSQL database

```bash
sudo -u postgres psql
```

Inside PostgreSQL:

```sql
CREATE DATABASE payrollsuite;
CREATE USER payrolluser WITH PASSWORD 'strong-password-here';
ALTER ROLE payrolluser SET client_encoding TO 'utf8';
ALTER ROLE payrolluser SET default_transaction_isolation TO 'read committed';
ALTER ROLE payrolluser SET timezone TO 'Asia/Kolkata';
GRANT ALL PRIVILEGES ON DATABASE payrollsuite TO payrolluser;
\q
```

## 4. Create environment file

Create a `.env` file in the project root with production values:

```env
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=your-domain.com,www.your-domain.com,server-ip
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.com,https://www.your-domain.com
DJANGO_SECURE_SSL_REDIRECT=1

DJANGO_DB_ENGINE=django.db.backends.postgresql
DJANGO_DB_NAME=payrollsuite
DJANGO_DB_USER=payrolluser
DJANGO_DB_PASSWORD=strong-password-here
DJANGO_DB_HOST=127.0.0.1
DJANGO_DB_PORT=5432
```

## 5. Run migrations and collect static files

```bash
source .venv/bin/activate
export $(grep -v '^#' .env | xargs)
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
```

## 6. Test Gunicorn

```bash
gunicorn payrollsuite.wsgi:application --bind 127.0.0.1:8000
```

If it loads without errors, stop it with `Ctrl+C`.

## 7. Create systemd service

Create `/etc/systemd/system/msa-office.service`:

```ini
[Unit]
Description=MSA Office Django
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/msa-office
EnvironmentFile=/var/www/msa-office/.env
ExecStart=/var/www/msa-office/.venv/bin/gunicorn payrollsuite.wsgi:application --bind 127.0.0.1:8000
Restart=always

[Install]
WantedBy=multi-user.target
```

Then enable it:

```bash
sudo chown -R www-data:www-data /var/www/msa-office
sudo systemctl daemon-reload
sudo systemctl enable msa-office
sudo systemctl start msa-office
sudo systemctl status msa-office
```

## 8. Point OpenLiteSpeed or Nginx to Gunicorn

Configure the web server as a reverse proxy to:

```text
http://127.0.0.1:8000
```

Also map:

- `/static/` -> `/var/www/msa-office/staticfiles/`
- `/media/` -> `/var/www/msa-office/media/`

If you use Hostinger's Django/OpenLiteSpeed VPS template, connect the site/domain to the Gunicorn app on port `8000` and make sure static/media are served directly by the web server.

## 9. Domain and SSL

- Point your domain's `A` record to the VPS IP.
- Enable SSL in Hostinger once DNS resolves.
- Keep `DJANGO_CSRF_TRUSTED_ORIGINS` set to your final `https://` domains.

## 10. Project-specific notes

- Main Django settings file: `payrollsuite/settings.py`
- WSGI app: `payrollsuite.wsgi:application`
- Static root: `staticfiles/`
- Media root: `media/`
- Database should be PostgreSQL in production

## Common mistakes to avoid

- Do not deploy on Hostinger shared hosting.
- Do not keep `DJANGO_DEBUG=1` in production.
- Do not use SQLite for multi-user production usage.
- Do not forget `collectstatic`.
- Do not forget to include your domain in `DJANGO_ALLOWED_HOSTS`.
