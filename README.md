# CN Asset Manager

Cloud asset discovery and cost management tool for TISAX compliance.

Discovers AWS and Azure resources across multiple accounts, tracks asset inventory with compliance metadata, and surfaces costs through a web interface.

## Quick Start

```bash
make setup          # install deps + migrate
make superuser      # create admin user
make redis          # start Redis (Docker)
make run            # start Django (terminal 1)
make celery         # start Celery worker (terminal 2)
make frontend-dev   # start Vite dev server (terminal 3)
```

Open <http://localhost:5173> — default login: `superadmin` / `changeme` (change immediately).

## Deploy

**Docker Compose** (local / single-host):

```bash
docker compose up -d
```

**Kubernetes (Helm chart from GHCR OCI registry):**

```bash
helm install cn \
  oci://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager \
  --version <X.Y.Z> --set app.secretKey="your-secret"
```

Pull the latest version: `helm show all oci://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager --version <X.Y.Z>`.

## CI/CD

GitHub Actions (`.github/workflows/`) builds and pushes on `main`:

| Artifact | Registry |
|---|---|
| Backend image (amd64 + arm64) | `ghcr.io/ashkmb/cn-asset-manager/backend` |
| Frontend image (amd64 + arm64) | `ghcr.io/ashkmb/cn-asset-manager/frontend` |
| Helm chart | `ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager` |

Single version source: `build-info.yml` at the repo root (`${major}.${minor}.${github.run_number}`).
