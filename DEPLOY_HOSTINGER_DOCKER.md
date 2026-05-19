# Hostinger Docker Deployment for `msa office`

This guide uses the existing `Dockerfile`, `docker-compose.yml`, and `entrypoint.sh` already present in this project.

## Before you start

- Use a Hostinger `VPS`, not shared hosting.
- Prefer the Hostinger `Docker` VPS template or `Ubuntu 24.04` with Docker installed.
- This project should run with `PostgreSQL`, not `SQLite`, in production.

Official Hostinger references:

- Docker VPS template: https://support.hostinger.com/en/articles/8306612-how-to-use-the-docker-vps-template
- VPS dashboard: https://support.hostinger.com/en/articles/5726606-how-to-use-the-vps-dashboard-in-hostinger
- VPS backups: https://support.hostinger.com/en/articles/1583232-how-to-back-up-or-restore-a-vps

## 1. Buy and prepare the VPS

In Hostinger:

- Buy `KVM 2`
- Choose the `Docker` template if available
- If Docker template is not available, choose `Ubuntu 24.04`

From the VPS overview page, copy:

- VPS IP
- root username
- root password

## 2. Point your domain to the VPS

Create these DNS records:

- `A` record for `@` -> `your VPS IP`
- `A` record for `www` -> `your VPS IP`

Wait for DNS to propagate.

## 3. Connect to the VPS

From Windows PowerShell:

```powershell
ssh root@YOUR_VPS_IP
```

If needed, use Hostinger Browser Terminal.

## 4. Install Docker if the template did not include it

Check first:

```bash
docker --version
docker compose version
```

If Docker is missing:

```bash
apt update
apt install -y docker.io docker-compose-plugin git
systemctl enable docker
systemctl start docker
```

## 5. Upload the project

Create a deployment folder:

```bash
mkdir -p /var/www
cd /var/www
```

Then do one of these:

- `Git` method:

```bash
git clone YOUR_REPOSITORY_URL msa-office
cd msa-office
```

- `ZIP/SFTP` method:
  Upload the project folder into `/var/www/msa-office`, then:

```bash
cd /var/www/msa-office
```

## 6. Create the production environment file

Create `.env` in `/var/www/msa-office`:

```env
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com,YOUR_VPS_IP
DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
DJANGO_SECURE_SSL_REDIRECT=0

DJANGO_DB_ENGINE=django.db.backends.postgresql
DJANGO_DB_NAME=payrollsuite
DJANGO_DB_USER=payrolluser
DJANGO_DB_PASSWORD=strong-password-here
DJANGO_DB_HOST=db
DJANGO_DB_PORT=5432
```

## 7. Update `docker-compose.yml` for production env loading

Your current compose file already works, but for production make sure the `web` service reads `.env`.

Use this pattern in the `web` service:

```yaml
env_file:
  - .env
```

You can keep the explicit `environment:` block or replace it fully with `env_file`.

## 8. Start the containers

From the project directory:

```bash
cd /var/www/msa-office
docker compose up -d --build
```

This project's `entrypoint.sh` already does:

- wait for PostgreSQL
- `python manage.py migrate`
- `python manage.py collectstatic --noinput`
- start `gunicorn`

## 9. Check container status

```bash
docker compose ps
docker compose logs web --tail 100
docker compose logs db --tail 100
```

If successful, Django should be running on:

```text
http://YOUR_VPS_IP:8000
```

## 10. Create the Django admin user

Run:

```bash
docker compose exec web python manage.py createsuperuser
```

## 11. Put Nginx in front of Docker

Install Nginx on the VPS:

```bash
apt update
apt install -y nginx
```

Create `/etc/nginx/sites-available/msa-office`:

```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    location /static/ {
        alias /var/www/msa-office/staticfiles/;
    }

    location /media/ {
        alias /var/www/msa-office/media/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the site:

```bash
ln -s /etc/nginx/sites-available/msa-office /etc/nginx/sites-enabled/msa-office
nginx -t
systemctl restart nginx
```

## 12. Enable SSL

Install Certbot:

```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

After SSL works, edit `.env`:

```env
DJANGO_SECURE_SSL_REDIRECT=1
```

Then restart the web container:

```bash
cd /var/www/msa-office
docker compose up -d
```

## 13. Useful Docker commands

Start:

```bash
docker compose up -d
```

Rebuild after code changes:

```bash
docker compose up -d --build
```

Stop:

```bash
docker compose down
```

See logs:

```bash
docker compose logs -f web
```

Open Django shell:

```bash
docker compose exec web python manage.py shell
```

## 14. Recommended production cleanup

These are recommended for production:

- Do not expose PostgreSQL port `5432` publicly unless you really need it
- Do not keep `adminer` public in production unless you protect it
- Keep `DJANGO_DEBUG=0`
- Use strong database and Django secret values

## 15. Safer production port idea

If you want Nginx to be the only public entrypoint, keep Django bound to localhost only. For example:

```yaml
ports:
  - "127.0.0.1:8000:8000"
```

This avoids exposing Gunicorn directly to the internet.
