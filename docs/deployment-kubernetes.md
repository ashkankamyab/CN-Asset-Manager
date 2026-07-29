# Deployment — Kubernetes (Helm)

The chart lives at `helm/cn-asset-manager/`. It can deploy with internal PostgreSQL/Redis (Bitnami subcharts) or point at external services. The published chart is at `oci://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager`.

## Quick install

```bash
helm install cn \
  oci://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager \
  --version 0.3.0 \
  --set app.secretKey="$(openssl rand -base64 48)" \
  --set postgresql.auth.password="$(openssl rand -base64 24)"
```

This installs with:

- `database.internal=true` → Bitnami PostgreSQL subchart
- `redis.internal=true` → Bitnami Redis subchart
- `ingress.enabled=true`, `ingress.className=nginx`, `ingress.host=cn-asset-manager.local`

## Architecture

```mermaid
flowchart LR
    I[Ingress / ALB / nginx] --> F[Deployment: frontend]
    I --> B[Deployment: backend]
    B --> DB[(postgres<br/>Bitnami or external)]
    B --> R[(redis<br/>Bitnami or external)]
    CW[Deployment: celery worker] --> DB
    CW --> R
    CB[Deployment: celery beat] --> R
    SVC[Service: backend] --> B
    SVCF[Service: frontend] --> F
```

## Values reference

The chart's `values.yaml` ships with **generic** defaults (`allowedHosts: "*"`, `secretKey: "change-me"`). You **must** override `app.secretKey` and ideally `app.allowedHosts` / `app.csrfTrustedOrigins` for any non-local deployment.

### App

| Key | Default | Notes |
|---|---|---|
| `app.secretKey` | `"change-me"` | **Required.** Set to a real value. |
| `app.debug` | `"False"` | `True` for troubleshooting only. |
| `app.allowedHosts` | `"*"` | Comma-separated. Lock down in production. |
| `app.csrfTrustedOrigins` | `""` | Comma-separated HTTPS origins. |
| `app.corsAllowedOrigins` | `""` | Comma-separated origins for the DRF API. |
| `admin.username` | `"admin"` | Initial superuser, created on first run if none exists. |
| `admin.password` | `"ChangeMe!"` | Change on first login. |
| `admin.email` | `"admin@example.com"` | |

### Database

| Key | Default | Notes |
|---|---|---|
| `database.type` | `postgres` | `postgres` / `mysql` / `sqlite` |
| `database.internal` | `true` | If `true`, deploy Bitnami subchart. If `false`, use `database.external.*` |
| `database.external.host` / `port` / `name` / `user` / `password` | `""` | Required when `internal=false` |
| `sqlite.storageClass` / `size` | `""` / `1Gi` | Used when `type=sqlite` and `internal=false` (i.e. external PVC). |

### Redis

| Key | Default | Notes |
|---|---|---|
| `redis.internal` | `true` | If `true`, deploy Bitnami subchart. |
| `redis.external.url` | `""` | e.g. `redis://my-redis:6379/0` |
| `redis.enabled` | `true` | Must mirror `redis.internal` (Helm subchart condition). |
| `redis.architecture` | `standalone` | `standalone` / `replication` |
| `redis.master.persistence.size` | `2Gi` | |

### Images

```yaml
image:
  backend:
    repository: ghcr.io/ashkmb/cn-asset-manager/backend
    tag: latest
  frontend:
    repository: ghcr.io/ashkmb/cn-asset-manager/frontend
    tag: latest
  pullPolicy: Always
```

The tag defaults to `latest`. Pin to a specific version in production (`tag: 0.3.0`).

### Ingress

```yaml
ingress:
  enabled: true
  className: nginx        # or "alb" on AWS
  host: cn-asset-manager.local
  annotations:
    # For AWS ALB:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/certificate-arn: arn:aws:acm:...
```

The chart ships no TLS configuration; bring your own (cert-manager, ACM, etc.).

## External database example

```bash
helm install cn \
  oci://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager \
  --version 0.3.0 \
  --set database.internal=false \
  --set database.external.host=db.prod.example.com \
  --set database.external.password="$DB_PASS" \
  --set redis.internal=false \
  --set redis.external.url="redis://redis.prod.example.com:6379/0" \
  --set app.secretKey="$APP_SECRET" \
  --set app.allowedHosts="assets.example.com" \
  --set app.csrfTrustedOrigins="https://assets.example.com"
```

## Common operations

```bash
# Lint
helm lint helm/cn-asset-manager

# Render locally
helm template cn helm/cn-asset-manager

# Upgrade
helm upgrade cn \
  oci://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager \
  --version 0.3.1

# Uninstall
helm uninstall cn
```

## Upgrading chart versions

The chart's `version` field follows the app version. New minor versions of the chart may add new required values — check the [release notes](https://github.com/ashkmb/CN-Asset-Manager/releases) before upgrading.
