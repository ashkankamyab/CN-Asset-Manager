# Development

## Project layout

```
CN-Asset-Manager/
├── backend/                  Django project root
│   ├── config/               settings, urls, celery, wsgi
│   ├── accounts/             CloudAccount model, cost rollups
│   ├── assets/               Asset, AssetCategory, DiscoveryJob
│   ├── discovery/            AWS + Azure discoverers, beat tasks
│   ├── authentication/       users, OIDC, password reset
│   ├── exports/              CSV exports
│   ├── dashboard/            index page aggregations
│   ├── templates/            Django template overrides
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── entrypoint.sh
│   └── manage.py
├── frontend/                 Vite + React 19 + TypeScript SPA
│   ├── src/
│   │   ├── pages/            route components
│   │   ├── components/
│   │   ├── api/              axios client + endpoints
│   │   └── ...
│   ├── package.json
│   └── vite.config.ts
├── helm/cn-asset-manager/    Helm chart
├── docs/                     this documentation
├── .github/workflows/        GitHub Actions CI/CD
├── docker-compose.yml
├── Makefile
├── build-info.yml            single source of version (used by CI)
└── README.md
```

## Common Make targets

```bash
make setup            # pip install + migrate + npm install
make run              # Django dev server with auto-reload
make celery           # celery worker
make redis            # docker compose up -d redis
make superuser        # createsuperuser
make shell            # Django shell
make frontend-dev     # Vite dev server (HMR)
make frontend-build   # tsc + vite build (production)
make discover         # one-off run of the discover_aws management command
make helm-lint        # helm lint helm/cn-asset-manager
make helm-template    # helm template cn helm/cn-asset-manager
make docker-build     # APP_VERSION=... docker compose build
make docker-up        # APP_VERSION=... docker compose up -d --build
```

## Running tests

There is no project-wide `make test` target yet; run them per app:

```bash
cd backend
python manage.py test
```

For one app:

```bash
python manage.py test assets
python manage.py test discovery
```

For a single test:

```bash
python manage.py test assets.tests.AssetModelTests.test_criticality_preserved_on_rediscovery
```

The frontend doesn't ship a test suite yet; the build runs `tsc -b && vite build` which is the type-check gate.

## Migrations

```bash
# After changing a model
cd backend
python manage.py makemigrations
python manage.py migrate
```

Migrations live next to their app: `backend/<app>/migrations/`. They are forward-only — never edit a committed migration. If you need to back out a schema change, write a new migration.

## Adding a new cloud service type

1. Add a new constant to `backend/discovery/aws_discoverer.py` (or `azure_discoverer.py`):

   ```python
   SERVICE_KINESIS = "KINESIS"
   ```

2. Add a `_discover_<service>` method to the discoverer that returns a list of resource dicts matching the schema in `BaseResourceDiscoverer.upsert_asset`.

3. Call it from `discover_all_resources`.

4. (Optional) If the service should be `CRITICAL` by default in PROD, add it to `PROD_CRITICAL_SERVICES` in `base_discoverer.py`.

5. Write a test in `backend/discovery/tests/`.

## Adding a new cloud provider

1. Create `backend/discovery/<provider>_discoverer.py` implementing `BaseResourceDiscoverer`.
2. Register it in `discoverer_factory.get_discoverer`.
3. Add a new value to `CloudAccount.CloudProvider`.
4. Generate + apply a migration for the new field value.
5. Update the UI's account-form template to include the new provider.

## Versioning

`build-info.yml` at the repo root is the single source of truth:

```yaml
artifactId: CnAssetManager
version:
  major: 0
  minor: 3
  patch: set-by-ci   # not used; CI sets the full semver
```

The CI build produces `${major}.${minor}.${github.run_number}` and applies it as:

- the Docker image tag (`backend:0.3.42`, `frontend:0.3.42`)
- the `latest` tag (via the multi-arch manifest)
- the Helm chart's `version` and `appVersion`

To bump the minor version, edit `build-info.yml` and push. Don't bump the patch — CI owns that.

## CI/CD (`.github/workflows/ci.yml`)

```mermaid
flowchart LR
    Push[git push to main] --> Prep[set-build-info]
    Prep --> Detect[detect-changes]
    Detect -- backend changed --> BB[build-backend<br/>multi-arch]
    Detect -- frontend changed --> BF[build-frontend<br/>multi-arch]
    Detect -- helm changed --> HP[push-helm]
    BB --> HP
    BF --> HP
    BB --> R1[(ghcr.io<br/>.../backend)]
    BF --> R2[(ghcr.io<br/>.../frontend)]
    HP --> R3[(ghcr.io<br/>.../charts/cn-asset-manager)]
```

The workflow uses `dorny/paths-filter` to skip builds for unchanged components, saving runner time. All three artifacts can also be built manually via **Run workflow → component: all**.

To make a manual run from the GitHub UI: **Actions → CI → Run workflow**.

## Code style

- **Python**: PEP 8 + Black (line length 100). Imports grouped stdlib / third-party / local.
- **TypeScript**: ESLint config in `frontend/`; strict mode is on.
- **Django templates**: 2-space indent, `{% load %}` at the top, no inline JS — load from the SPA or use HTMX attributes.

## Debugging discovery

Run a one-off discovery for a single account from the shell:

```bash
cd backend
python manage.py shell

from discovery.tasks import run_discovery
from accounts.models import CloudAccount
acct = CloudAccount.objects.get(name="my-prod")
job = run_discovery(account_id=acct.id)
print(job.id)   # UUID
```

Then tail the celery worker logs to see what the discoverer did. Failures are recorded on the `DiscoveryJob` row (status, error_message) and surfaced on the job detail page.

## Useful shell snippets

```python
# Re-trigger a failed job
from discovery.tasks import run_discovery
from accounts.models import CloudAccount
run_discovery(account_id=CloudAccount.objects.first().id)

# Force-recompute default criticality for all assets of an account
# (use only if you've changed the criticality rules)
from assets.models import Asset
for a in Asset.objects.filter(cloud_account=my_acct):
    a.save()  # upsert preserves manual values; use a one-off script to reset

# Decommision everything older than 90 days
from django.utils import timezone
from datetime import timedelta
Asset.objects.filter(
    last_seen_at__lt=timezone.now() - timedelta(days=90),
    decommissioned=False,
).update(decommissioned=True, decommissioned_at=timezone.now())
```
