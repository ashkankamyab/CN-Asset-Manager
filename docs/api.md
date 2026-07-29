# API Reference

The backend exposes two parallel surfaces:

- **Django REST Framework** JSON API under `/api/...` — used by the React SPA.
- **Server-rendered Django views** under `/...` — used by the legacy HTML pages (mostly auto-redirecting to the SPA).

This page documents the JSON API.

## Conventions

- All endpoints are JSON (`Content-Type: application/json`).
- Authentication is **session cookie** for browser flows (the SPA logs in via the HTML form) and **basic auth / token** for CLI use.
- Filters use query-string params: `?cloud_provider=AWS&criticality=CRITICAL`.
- Pagination is **limit/offset**, with a default page size of 50 and a max of 200. Response shape:

  ```json
  {
    "count": 1234,
    "next":  "?page=2",
    "previous": null,
    "results": [ ... ]
  }
  ```

## Cloud accounts

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/accounts/` | List. Filter `?cloud_provider=AWS` or `=AZURE`, `?environment=PROD`. |
| `POST` | `/api/accounts/` | Create. Body has `name`, `cloud_provider`, `environment`, `credentials`, optional `default_data_classification`, `discovery_interval_hours`. |
| `GET` | `/api/accounts/{id}/` | Detail. |
| `PATCH` | `/api/accounts/{id}/` | Update. |
| `DELETE` | `/api/accounts/{id}/` | Soft-delete (sets `is_active=False`); assets are preserved. |
| `POST` | `/api/accounts/{id}/test_connection/` | Verifies credentials without running discovery. Returns `{"success": true/false, "message": "..."}`. |

## Assets

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/assets/` | List. Filters: `cloud_provider`, `cloud_account`, `cloud_region`, `service_type`, `data_classification`, `criticality`, `status`, `environment`, `decommissioned` (default `false`), `stale` (boolean, uses `last_seen_at < now - threshold`). |
| `POST` | `/api/assets/` | Create manually (rare; discovery is the normal path). |
| `GET` | `/api/assets/{id}/` | Detail. Includes `metadata`, `tags`, `ip_addresses`, `dns_names`, related `AssetRelationship` rows. |
| `PATCH` | `/api/assets/{id}/` | Update user-editable fields. You can change `data_classification`, `criticality`, `notes`, `decommissioned`. You **cannot** change cloud-derived fields like `cloud_resource_id` through this endpoint. |
| `DELETE` | `/api/assets/{id}/` | Hard delete. Bypasses the `decommissioned` soft-delete flag — use with care. |
| `POST` | `/api/assets/bulk_update/` | Body: `{"ids": [...], "patch": {...}}`. Used by the list view's bulk actions. |
| `POST` | `/api/assets/bulk_add_dependency/` | Body: `{"source_id": "...", "target_ids": [...]}`. Adds `AssetRelationship` rows in bulk. |

## Asset categories

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/categories/` | List. |
| `POST` | `/api/categories/` | Create. |
| `PATCH` | `/api/categories/{id}/` | Update. |
| `DELETE` | `/api/categories/{id}/` | Delete (only if no assets reference it). |

## Asset relationships

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/relationships/` | List. |
| `POST` | `/api/relationships/` | Create a single relationship. |
| `DELETE` | `/api/relationships/{id}/` | Delete. |

## Discovery jobs

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/discovery/jobs/` | List. Filter `?cloud_account=ID&status=RUNNING`. |
| `GET` | `/api/discovery/jobs/{id}/` | Detail. Includes `total_discovered`, `new_assets`, `updated_assets`, `error_count`, and the error list. |
| `POST` | `/api/discovery/trigger/` | Body: `{"cloud_account_id": "..."}`. Enqueues a job. Returns the new `DiscoveryJob` summary. |

## Dashboard

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/dashboard/` | Aggregations for the index page (counts by provider, by criticality, by environment, plus recent jobs). |

## Exports

| Method | Path | Notes |
|---|---|---|
| `GET` | `/assets/export/csv/` | Streamed CSV of the current asset list. Honors the same filters as `GET /api/assets/`. |
| `GET` | `/assets/export/excel/` | Same as above but `.xlsx`. |

## Authentication

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/auth/csrf/` | Returns the CSRF token for the session. |
| `GET` | `/api/auth/me/` | Current user. `{"username": "...", "email": "...", "is_superuser": bool, "auth_source": "local" / "oidc"}`. |
| `POST` | `/api/auth/login/` | Body: `{"username", "password"}`. Sets session cookie. |
| `POST` | `/api/auth/logout/` | Clears the session. |
| `POST` | `/api/auth/change-password/` | Body: `{"old_password", "new_password"}`. Invalidates other sessions. |
| `POST` | `/api/auth/forgot-password/` | Body: `{"email"}`. Sends a reset link if the email is known. |
| `POST` | `/api/auth/reset-password/` | Body: `{"token", "new_password"}`. |
| `GET` | `/api/auth/config/` | Public OIDC config (used by the login page to render the OIDC button). |
| `GET` | `/oidc/authenticate/` | Redirects to the IdP. No-op if OIDC is disabled. |
| `GET` | `/oidc/callback/` | OIDC redirect target. |

## Error shape

DRF returns standard `{ "detail": "..." }` for most errors. The notable non-standard case:

| Endpoint | Response on failure |
|---|---|
| `POST /api/accounts/{id}/test_connection/` | `{"success": false, "message": "..."}` (HTTP 200) |
| `POST /api/discovery/trigger/` | `{"success": false, "message": "..."}` if the account is not active, otherwise enqueues and returns 202 with the job summary |

## Versioning

The API is **unversioned**. Breaking changes are gated behind a major version bump of the app and a flag-day in the SPA. Until then, the SPA and the backend ship together.
