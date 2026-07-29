# Configuration

All runtime configuration is environment-variable driven. The backend reads `.env` from the project root via `django-environ`. There is no in-app config file.

## Core

| Variable | Default | Notes |
|---|---|---|
| `SECRET_KEY` | `django-insecure-change-me-in-production` | **Set in production.** Generate with `openssl rand -base64 48`. |
| `DEBUG` | `False` | `True` for local dev only. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated. Must include your public hostname. |

## Database

If `DATABASE_URL` is set it takes precedence; otherwise the app falls back to a local SQLite file at `backend/db/db.sqlite3`.

```bash
# SQLite (default; no DATABASE_URL)
# DATABASE_URL=

# PostgreSQL
DATABASE_URL=postgres://cn_user:CHANGE_ME@localhost:5432/cn_assets

# MySQL
DATABASE_URL=mysql://cn_user:CHANGE_ME@localhost:3306/cn_assets
```

The Docker Compose stack injects `DATABASE_URL` from `POSTGRES_*` vars automatically. The Helm chart supports `postgresql.enabled=true` (Bitnami subchart) or `database.internal=false` to point at an external DB.

## Redis / Celery

```bash
CELERY_BROKER_URL=redis://localhost:6379/0
# CELERY_RESULT_BACKEND=redis://localhost:6379/0   # optional, defaults to broker URL
```

If unset, the app falls back to `redis://localhost:6379/0` for the broker.

## Discovery

```bash
AWS_DEFAULT_REGION=eu-central-1
DISCOVERY_REGIONS=eu-central-1,us-east-1,us-west-2
```

`DISCOVERY_REGIONS` is a comma-separated list of regions to scan. Per-account overrides exist on the `CloudAccount` model.

## Cloud provider credentials

Credentials live on the `CloudAccount` model (encrypted at rest) and are configured per-account through the UI. They are **not** environment variables. The two exceptions are development-only:

```bash
# For local ad-hoc testing without a CloudAccount record
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_SESSION_TOKEN=...         # if using STS short-lived creds

AZURE_TENANT_ID=...
AZURE_CLIENT_ID=...
AZURE_CLIENT_SECRET=...
```

## OIDC

See [Authentication](./authentication.md) for the full OIDC flow. The relevant env vars:

```bash
OIDC_ENABLED=False
OIDC_CLIENT_ID=
OIDC_CLIENT_SECRET=
OIDC_AUTHORITY_URL=                              # e.g. https://login.microsoftonline.com/<tenant>/v2.0
OIDC_AUTHORIZATION_ENDPOINT=
OIDC_TOKEN_ENDPOINT=
OIDC_USER_ENDPOINT=
```

These are **database-backed** in production (admin UI) but the env-var defaults are used as the bootstrap when the `Settings` row is empty.

## Admin bootstrap

On first startup, the entrypoint creates an initial superuser from these env vars (no-op if a superuser already exists):

```bash
ADMIN_USERNAME=admin
ADMIN_PASSWORD=ChangeMe!
ADMIN_EMAIL=admin@example.com
```

## Data Classification

Each `Asset` carries a `data_classification` enum. The full set:

| Value | Meaning |
|---|---|
| `PUBLIC` | Publicly available information |
| `INTERNAL` | Internal use only |
| `CONFIDENTIAL` | Confidential business data |
| `RESTRICTED_EXTERNAL` | Restricted to specific external parties (e.g. partner data) |

Each `CloudAccount` also has a `default_data_classification` (default `INTERNAL`) that is applied to new assets during discovery if the cloud-side tag is missing.

`criticality` (separate field) uses `LOW / MEDIUM / HIGH / CRITICAL`. It defaults from `default_criticality(environment, service_type)` on first discovery; the rules are in `discovery/base_discoverer.py`:

```mermaid
flowchart LR
    A[New asset discovered] --> B{environment}
    B -- PROD --> C{service_type in<br/>PROD_CRITICAL_SERVICES?}
    C -- yes --> D[CRITICAL]
    C -- no --> E[HIGH]
    B -- DEV --> F[LOW]
    B -- STAGING / SHARED --> G[MEDIUM]
```

`PROD_CRITICAL_SERVICES` = `RDS, ELASTICACHE, OPENSEARCH, SQL_DATABASE, COSMOS_DB, REDIS_CACHE, MSK, EVENT_HUB, COGNITO`. **Manual overrides in the UI are preserved on rediscovery.**

## AWS Permissions

The IAM principal used for discovery needs at minimum:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ec2:Describe*",
        "rds:Describe*",
        "elasticache:Describe*",
        "s3:GetBucketTagging",
        "s3:GetBucketLocation",
        "s3:ListAllMyBuckets",
        "lambda:ListFunctions",
        "lambda:GetFunctionConfiguration",
        "iam:ListRoles",
        "iam:GetRole",
        "sts:GetCallerIdentity"
      ],
      "Resource": "*"
    }
  ]
}
```

For multi-account discovery, the role in each target account trusts the management account's role and grants the same permissions.

## Azure Permissions

The service principal needs the **Reader** built-in role on each target subscription. Resource Graph queries (`Microsoft.ResourceGraph/resources/read`) are issued from the discoverer and may also need to be granted at the tenant level for cross-subscription views.
