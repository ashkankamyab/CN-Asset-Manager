# Architecture

## High-level

```mermaid
flowchart LR
    User[User browser]
    LB[Reverse proxy / ingress]
    FE[Frontend<br/>Vite + React SPA]
    BE[Backend<br/>Django + DRF]
    DB[(PostgreSQL / MySQL / SQLite)]
    R[Redis<br/>broker + result]
    CW[Celery worker]
    CB[Celery beat]
    AWS[(AWS APIs)]
    AZ[(Azure APIs)]
    CE[Cost Explorer / Azure Cost Mgmt]

    User --> LB --> FE --> BE
    BE --> DB
    BE -- enqueue --> R
    R --> CW
    CB -- schedule --> R
    CW --> AWS
    CW --> AZ
    CW --> CE
    CW --> DB
```

The browser talks to the **frontend** (static SPA), which talks to the **backend** REST API. The backend serves both the API and server-rendered Django templates (legacy views). All long-running work — cloud discovery and cost refresh — runs in **Celery workers**, not in the web request path. **Celery beat** schedules two recurring jobs: discovery (hourly) and cost refresh (every 6 hours).

## Apps

The Django project is split into one app per bounded context:

| App | Responsibility |
|---|---|
| `accounts` | Cloud accounts (AWS/Azure credentials), cost rollups, multi-account discovery orchestration |
| `assets` | `Asset`, `AssetCategory`, `AssetRelationship`, `DiscoveryJob` |
| `discovery` | Provider-specific discoverers (`aws_discoverer.py`, `azure_discoverer.py`), the abstract `BaseResourceDiscoverer`, scheduling |
| `authentication` | Local users + OIDC (`mozilla_django_oidc`), `AuthSource` enum (`local` / `oidc`) |
| `exports` | CSV export of asset lists |
| `dashboard` | Aggregations shown on the index page |
| `config` | Django settings, Celery, URL conf |

## Discovery pipeline

```mermaid
sequenceDiagram
    participant UI as Web UI
    participant V as Django view
    participant Q as Celery broker (Redis)
    participant W as Worker
    participant D as Discoverer (AWS/Azure)
    participant C as Cloud APIs
    participant DB as Database

    UI->>V: POST /discovery/jobs (account_id)
    V->>DB: create DiscoveryJob(PENDING)
    V->>Q: enqueue run_discovery_task
    V-->>UI: redirect to job detail

    Q->>W: deliver task
    W->>DB: update DiscoveryJob(RUNNING)
    W->>D: get_discoverer(account).discover_all_resources()
    D->>C: list + describe resources
    C-->>D: paginated results
    D-->>W: list[resource_dict]
    loop per resource
        W->>DB: upsert Asset (preserves manual fields)
    end
    W->>DB: update DiscoveryJob(SUCCEEDED/FAILED)
```

The discoverer is selected by `discoverer_factory.get_discoverer(account)` based on `account.cloud_provider`. The upsert is keyed on the cloud-side identifier (`cloud_resource_identifier`, falling back to `(cloud_resource_id, cloud_account, cloud_region)`, falling back to `(name, cloud_account, service_type)`). See [Discovery](./discovery.md) for the full upsert contract.

## Recurring jobs

```mermaid
flowchart LR
    Beat[Celery beat]
    D1[check_scheduled_discovery<br/>every 1h]
    D2[refresh_costs_task<br/>every 6h]
    W[Worker]

    Beat --> D1 --> W
    Beat --> D2 --> W
```

Defined in `config/settings.py` under `CELERY_BEAT_SCHEDULE`. The discovery task decides per-account whether the configured interval has elapsed and enqueues a real `run_discovery_task` if so.

## Data model (essentials)

```mermaid
erDiagram
    CloudAccount ||--o{ Asset : owns
    CloudAccount ||--o{ DiscoveryJob : "scanned by"
    CloudAccount ||--o{ CostRecord : "has costs"
    AssetCategory ||--o{ Asset : classifies
    Asset ||--o{ AssetRelationship : "source/target"
    DiscoveryJob ||--o{ Asset : "produces"

    CloudAccount {
        string cloud_provider  "AWS or AZURE"
        string environment     "PROD/STAGING/DEV/SHARED"
        json  credentials      "encrypted at rest"
        bool  is_active
        int   discovery_interval_hours
    }
    Asset {
        string  cloud_resource_identifier  "ARN / Azure resource ID"
        string  cloud_resource_id
        string  service_type
        string  data_classification        "PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED_EXTERNAL"
        string  criticality                "LOW/MEDIUM/HIGH/CRITICAL"
        string  status
        json    tags
        json    metadata
        string  decommissioned
        datetime last_seen_at
    }
    DiscoveryJob {
        string status       "PENDING/RUNNING/SUCCEEDED/FAILED"
        int    total_discovered
        int    new_assets
        int    updated_assets
        text   error_message
    }
```

`data_classification` and `criticality` are the only compliance signals; see [the data classification model](./configuration.md#data-classification) for the full set of allowed values.
