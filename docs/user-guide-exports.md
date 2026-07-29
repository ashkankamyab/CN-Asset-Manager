# User Guide — Exports

CN Asset Manager exports the current filtered asset list to CSV. This is the same data the list view shows, just on disk.

## From the UI

**Assets → (apply filters) → Export to CSV**

The export honors the current filter set. Filters and the search box are reflected verbatim in the export.

## From the API

```bash
curl -b cookies.txt \
  "https://cn.example.com/api/exports/assets.csv?cloud_provider=AWS&criticality=CRITICAL" \
  -o assets.csv
```

The endpoint is a streamed response (chunked transfer encoding), so it works for very large result sets without buffering everything in memory.

## CSV schema

The CSV has a fixed column order. Extra fields are appended at the end if they're populated.

| Column | Source field |
|---|---|
| `asset_id` | `Asset.asset_id` (the local CN Asset Manager ID) |
| `name` | `Asset.name` |
| `cloud_provider` | `AWS` or `AZURE` |
| `cloud_account` | parent account's `name` |
| `cloud_region` | `Asset.cloud_region` |
| `service_type` | `Asset.service_type` |
| `status` | `Asset.status` |
| `data_classification` | `Asset.data_classification` |
| `criticality` | `Asset.criticality` |
| `environment` | inherited from parent account |
| `cloud_resource_id` | the cloud-side resource ID (e.g. `i-0123abc...`) |
| `cloud_resource_identifier` | the full ARN / Azure resource ID |
| `decommissioned` | `true` / `false` |
| `decommissioned_at` | ISO 8601 timestamp if decommissioned |
| `last_seen_at` | ISO 8601 timestamp |
| `first_seen_at` | ISO 8601 timestamp |
| `notes` | `Asset.notes` (multiline preserved; newlines are escaped as `\n` inside the quoted field) |
| `tags` | JSON-encoded `Asset.tags` |
| `metadata` | JSON-encoded `Asset.metadata` |
| `ip_addresses` | semicolon-joined |
| `dns_names` | semicolon-joined |
| `url` | if set |
| `cost_last_30d` | USD; if cost data is available for the asset's account+service |

## Notes on cost data

`cost_last_30d` is the cost for the **service type** in the **account's** primary region, for the trailing 30 days, as a single number. It's the cheapest way to get "where is the money going" into a spreadsheet; it does not break down by individual resource because the upstream Cloud Cost APIs do not (in most cases) provide per-resource costs for the time range covered by a free-tier account. If you need per-resource cost data, ingest CUR (AWS) or FOCUS (Azure) into your data warehouse and join to the export on `cloud_resource_id`.

## Re-importing

The CSV is **not** an input format. There is no upload path; assets are always created by the discoverer. The CSV is for downstream consumers (spreadsheets, BI tools, audit packages).
