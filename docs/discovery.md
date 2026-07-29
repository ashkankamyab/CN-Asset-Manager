# Discovery

Discovery scans a cloud account (AWS or Azure) for resources and upserts them into the `Asset` table. It's the core of CN Asset Manager.

## Lifecycle of a job

```mermaid
stateDiagram-v2
    [*] --> PENDING : User clicks "Run Discovery"<br/>(or scheduled beat)
    PENDING --> RUNNING : Worker picks up task
    RUNNING --> SUCCEEDED : All resources upserted
    RUNNING --> FAILED : Unhandled exception
    RUNNING --> PARTIAL : Some discoverer methods errored
```

`PARTIAL` is set when individual resource listings fail but the job as a whole completes; the error list is stored on the `DiscoveryJob` row. The UI shows the count of errors and lets you drill in.

## How a job runs

```mermaid
sequenceDiagram
    participant V as Django view (run_discovery)
    participant DB as Database
    participant Q as Celery
    participant W as Worker
    participant D as Discoverer
    participant API as Cloud APIs

    V->>DB: DiscoveryJob(status=PENDING, account=account)
    V->>Q: run_discovery_task.delay(job_id)
    V-->>V: redirect to job detail

    Q->>W: deliver
    W->>DB: status=RUNNING, started_at=now
    W->>D: get_discoverer(account)
    D->>API: list_resources / describe_*
    API-->>D: pages of resources
    D-->>W: list[resource_dict]
    loop per resource
        W->>DB: Asset.objects.update_or_create(...)
    end
    W->>DB: status=SUCCEEDED, total/new/updated counters
```

The view lives in `discovery/views.py` (`run_discovery`), the task in `discovery/celery_tasks.py` (`run_discovery_task`), and the discoverer factory in `discovery/discoverer_factory.py`.

## Per-provider discoverers

### AWS (`discovery/aws_discoverer.py`)

- Uses **boto3**.
- Assumes a role in the target account via STS (`sts:AssumeRole`).
- For management-account scans, uses the boto3 session directly.
- Resources are listed via per-service `list_*` + `describe_*` calls (EC2, RDS, S3, Lambda, IAM, ELB, etc.). The full list of supported service types lives in the `SERVICE_*` constants at the top of the file.

### Azure (`discovery/azure_discoverer.py`)

- Uses the **Azure Resource Graph** for most resource types — one query covers all subscriptions.
- Falls back to per-service SDKs for services the Resource Graph doesn't surface well (e.g. cost data from the **Cost Management API**).
- The service principal is created from the `credentials` JSON on the `CloudAccount` row; no env-var credentials are read at discoverer-runtime.

Both discoverers implement the abstract interface in `discovery/base_discoverer.py`:

```python
class BaseResourceDiscoverer(ABC):
    @abstractmethod
    def discover_all_resources(self) -> list[dict]: ...
    @abstractmethod
    def test_connection(self) -> bool: ...
```

## The upsert contract

`BaseResourceDiscoverer.upsert_asset(resource_dict, account)` is the only path through which assets enter the database. The contract:

```mermaid
flowchart TB
    A[resource_dict from cloud] --> B{cloud_resource_identifier?}
    B -- yes --> C[lookup by identifier]
    B -- no --> D{cloud_resource_id + region?}
    D -- yes --> E[lookup by id+region]
    D -- no --> F[lookup by name+account+service]
    C --> G[get_or_create]
    E --> G
    F --> G
    G --> H{Exists?}
    H -- no --> I[set all defaults<br/>including default criticality]
    H -- yes --> J[update only safe fields<br/>preserve manual criticality/data_classification]
```

The full key-priority list, in order:

1. `cloud_resource_identifier` (ARN for AWS, full Azure resource ID)
2. `cloud_resource_id` + `cloud_account` + `cloud_region`
3. `name` + `cloud_account` + `service_type`

On **create** (first discovery), the asset is given a default `criticality` from `default_criticality(environment, service_type)`. On **update** (re-discovery of an existing asset), the **manual fields are preserved** — `criticality`, `data_classification`, `notes`, `decommissioned`, and any other user-editable fields. The discoverer only refreshes the cloud-side facts (name, status, tags, metadata, IPs, DNS, last_seen_at).

This is what makes the tool safe to re-run: you can tag an asset as `CRITICAL` in the UI and the next scan will leave that tag alone.

## Default criticality rules

Set in `discovery/base_discoverer.py`:

| Environment | Service | Default criticality |
|---|---|---|
| PROD | RDS, ELASTICACHE, OPENSEARCH, SQL_DATABASE, COSMOS_DB, REDIS_CACHE, MSK, EVENT_HUB, COGNITO | `CRITICAL` |
| PROD | anything else | `HIGH` |
| STAGING / SHARED | any | `MEDIUM` |
| DEV | any | `LOW` |

These are the **only** times a new asset's criticality is set automatically. After that, the UI is the source of truth.

## Recurring discovery

`celery beat` runs `check_scheduled_discovery` every hour. The task iterates active `CloudAccount` rows and, for each whose `discovery_interval_hours` has elapsed since the last run, enqueues a real `run_discovery_task`.

```mermaid
flowchart LR
    Beat[celery beat<br/>every 1h] --> C[check_scheduled_discovery]
    C --> A{elapsed since last run<br/>>= interval?}
    A -- yes --> Q[enqueue run_discovery_task]
    A -- no --> Skip[skip]
```

Setting `interval=0` on a `CloudAccount` disables scheduled discovery for that account; it can still be triggered manually.

## Filtering

The assets list has filters for:

- `cloud_provider` (AWS / Azure)
- `cloud_account` (one or more)
- `cloud_region` (one or more)
- `service_type`
- `status`
- `data_classification`
- `criticality`
- `environment` (from the parent account)
- `decommissioned` (default: exclude)

A **stale-resource** filter highlights assets whose `last_seen_at` is older than the configured threshold (used to catch resources that disappeared between scans — the asset is preserved but flagged).

## Manual re-discovery

`Discovery → Run Discovery` kicks off a one-off job for a single account. The job is identical to a scheduled one; it just bypasses the interval check. Re-discovery does **not** delete assets that vanished from the cloud — it sets `last_seen_at` and the stale filter surfaces them. To remove an asset, use the **Decommission** action on the asset detail page, or **Hard delete** if you really need it gone from the database.
