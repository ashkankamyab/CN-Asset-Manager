# Getting Started

This page gets a fresh checkout running locally. The default stack assumes SQLite + local Redis; production-style deployments use PostgreSQL and the full Docker Compose / Helm chart (see [Deployment](./deployment-docker-compose.md)).

## Prerequisites

- **Python 3.11+**
- **Node.js 20+** and **npm**
- **Docker** (for Redis, and optionally for Postgres)
- `make`

## 1. Clone and configure

```bash
git clone https://github.com/ashkmb/CN-Asset-Manager.git
cd CN-Asset-Manager
cp .env.example .env
```

The shipped `.env.example` configures SQLite (no `DATABASE_URL`) and `localhost` Redis. The defaults are safe for local development.

## 2. Install dependencies

```bash
make setup
```

This runs `pip install -r backend/requirements.txt`, `python manage.py migrate`, and `npm install` in `frontend/`.

## 3. Create an admin user

```bash
make superuser
```

The interactive prompt asks for username, email, and password. Use whatever you like; the default in the README (`superadmin` / `changeme`) is only for the first-run flow if you skip this step.

## 4. Start Redis

```bash
make redis
```

This brings up the `redis:7-alpine` container via `docker compose up -d redis`. If you already have Redis running on `localhost:6379`, skip this.

## 5. Start the three processes

Open three terminals:

```bash
# Terminal 1 — Django dev server (auto-reload)
make run
# → http://localhost:8000

# Terminal 2 — Celery worker (executes discovery + cost jobs)
make celery

# Terminal 3 — Vite dev server (frontend with HMR)
make frontend-dev
# → http://localhost:5173
```

Open <http://localhost:5173> and log in with the credentials from step 3.

## 6. (Optional) Seed a cloud account

Discovery is useless without a `CloudAccount`. Add one through the UI:

1. **Cloud Accounts → Add Account**
2. Pick **AWS** or **AZURE**.
3. Fill in credentials:
   - **AWS**: an IAM user's access key + secret **with `sts:AssumeRole` permission**, plus the role ARN to assume in each target account.
   - **Azure**: a service principal's tenant ID / client ID / client secret with **Reader** on the target subscription.
4. Set `environment` (PROD/STAGING/DEV/SHARED) — this drives default `criticality` for new assets.
5. Save, then **Test Connection** to confirm credentials work.
6. **Run Discovery** to start a one-off scan.

See [AWS Permissions](./configuration.md#aws-permissions) and [Azure Permissions](./configuration.md#azure-permissions) for the minimal IAM set.

## Verifying the install

```bash
make run                  # Django on :8000
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/   # → 302 (redirects to /accounts/login/)
```

Open <http://localhost:5173> and you should see the dashboard with empty-state widgets ("No accounts yet", "No recent discoveries").

## What's next

- [Configuration](./configuration.md) — every env var, OIDC setup, data classification values
- [Discovery](./discovery.md) — how the upsert works, the criticality rules, manual overrides
- [Deployment: Docker Compose](./deployment-docker-compose.md) or [Deployment: Kubernetes](./deployment-kubernetes.md) when you're ready to ship
