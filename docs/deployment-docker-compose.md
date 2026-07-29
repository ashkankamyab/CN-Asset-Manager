# Deployment — Docker Compose

The Compose stack is the recommended way to run a single-host deployment. It runs four services:

```mermaid
flowchart LR
    U[Browser] --> N[nginx<br/>frontend container]
    N --> B[backend<br/>Django + gunicorn]
    B --> P[(postgres)]
    B --> R[(redis)]
    C[celery worker] --> B
    C --> R
    CB[celery beat] --> R
    C --> P
    CB --> P
```

| Service | Image | Role |
|---|---|---|
| `postgres` | `postgres:16-alpine` | Primary database |
| `redis` | `redis:7-alpine` | Celery broker |
| `backend` | `ghcr.io/ashkmb/cn-asset-manager/backend` | Django + gunicorn |
| `celery` | same backend image, different command | Celery worker |
| `celery-beat` | same backend image, different command | Celery beat scheduler |
| `frontend` | `ghcr.io/ashkmb/cn-asset-manager/frontend` | nginx serving the SPA |

`celery` and `celery-beat` reuse the backend image with overridden `command` — no separate image.

## Quick start

```bash
cp .env.example .env
# Edit .env: at minimum set SECRET_KEY and POSTGRES_PASSWORD to real values
docker compose up -d
```

Then create the first superuser (the env-var bootstrap may have done it already):

```bash
docker compose exec backend python manage.py createsuperuser
```

The frontend is on `http://<host>:80`, the API on `:8000`.

## Environment variables

The Compose file reads from `.env` for `POSTGRES_*` and backend env. The relevant block in `docker-compose.yml`:

```yaml
services:
  backend:
    image: ghcr.io/ashkmb/cn-asset-manager/backend:latest
    env_file: .env
    environment:
      DATABASE_URL: postgres://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}
      CELERY_BROKER_URL: redis://redis:6379/0
      ADMIN_USERNAME: ${ADMIN_USERNAME:-admin}
      ADMIN_PASSWORD: ${ADMIN_PASSWORD:-ChangeMe!}
      ADMIN_EMAIL: ${ADMIN_EMAIL:-admin@example.com}
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_started }
```

`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` must be set in `.env`. The default `APP_VERSION=dev` is used if not set; the GitHub Actions pipeline sets it from `build-info.yml` at build time.

## Image versioning

Images are tagged with both a semver and `latest`. The semver is `${major}.${minor}.${github.run_number}` from `build-info.yml` (currently `0.3.x`).

To pin to a specific version:

```bash
BACKEND_TAG=0.3.42 FRONTEND_TAG=0.3.42 docker compose pull
BACKEND_TAG=0.3.42 FRONTEND_TAG=0.3.42 docker compose up -d
```

To always run the latest:

```bash
docker compose pull
docker compose up -d
```

## Health checks

There are no `healthcheck:` blocks in the Compose file today. Verify the stack manually:

```bash
docker compose ps                       # all services "running"
docker compose logs backend            # look for "Starting gunicorn"
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/   # → 302
```

## Database backups

Postgres data lives in the named volume `postgres-data`. Snapshot it with the standard Docker volume backup idiom:

```bash
docker compose exec -T postgres pg_dump -U $POSTGRES_USER $POSTGRES_DB | gzip > backup-$(date +%F).sql.gz
```

Restore:

```bash
gunzip -c backup-2026-07-29.sql.gz | docker compose exec -T postgres psql -U $POSTGRES_USER -d $POSTGRES_DB
```

## Upgrading

```bash
git pull
docker compose pull
docker compose up -d
docker compose exec backend python manage.py migrate
```

Migrations are forward-only; do not skip this step.

## Production notes

- Set `SECRET_KEY` to a real value (`openssl rand -base64 48`).
- Set `ALLOWED_HOSTS` to your real hostname(s).
- Put a TLS-terminating reverse proxy (Caddy, nginx, Traefik) in front of the frontend container.
- Set `DEBUG=False` (the default).
- Schedule `pg_dump` as a cron job on the host.
