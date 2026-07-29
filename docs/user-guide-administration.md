# User Guide — Administration

The **Admin** page (superuser only) is for managing users, deployment-level settings, and Django-level data.

## Users

| Action | How |
|---|---|
| Add a user | **Admin → Users → New** — set username, email, password, superuser/staff flags |
| Reset a user's password | **Admin → Users → (select) → Set password** — also invalidates their other sessions |
| Disable a user | **Admin → Users → (select) → Active = off** — they can no longer log in, but their past actions remain in the audit log |
| Promote to superuser | **Admin → Users → (select) → Permissions → Superuser status** — gives access to `/admin/` and the Admin UI |
| See a user's `auth_source` | **Admin → Users → (select) → Auth source** — `local` or `oidc` |

OIDC users appear in the same list as local users, but their password is managed at the IdP and you cannot reset it from CN Asset Manager.

## Settings

The **Settings** page holds deployment-wide configuration. Most fields are OIDC settings (see [Authentication](./authentication.md#enabling-oidc)):

| Field | Effect |
|---|---|
| `OIDC_ENABLED` | Show the OIDC login button |
| `OIDC_AUTHORITY_URL` | The OIDC issuer URL |
| `OIDC_CLIENT_ID` | The application client ID at the IdP |
| `OIDC_CLIENT_SECRET` | Stored encrypted; not returned in the API response |
| `OIDC_AUTHORIZATION_ENDPOINT` | Optional override |
| `OIDC_TOKEN_ENDPOINT` | Optional override |
| `OIDC_USER_ENDPOINT` | Optional override |

When the row is empty, the env-var defaults are used (see [Configuration](./configuration.md#oidc)). When the row is populated, the DB values win on every request.

## Per-account default data classification

The **Cloud Accounts → Edit** form has a `default_data_classification` field. This is the value applied to new assets during discovery if the cloud-side tag does not specify one. Changing it does **not** retroactively change existing assets — the per-asset value is preserved. To re-classify a large set, use the bulk-update action on the assets list.

## Stale threshold

The **stale** filter on the assets list uses a per-account threshold (default 7 days). Edit the threshold on the account detail page; the change is picked up by the next page load.

## Django admin

CN Asset Manager uses Django's built-in admin for low-level operations:

- **`/admin/authentication/user/`** — user CRUD, password reset, group membership
- **`/admin/accounts/cloudaccount/`** — account CRUD, including encrypted credentials (read-only; copy in the form to update)
- **`/admin/assets/asset/`** — asset CRUD including hard delete; useful for data fixups
- **`/admin/discovery/discoveryjob/`** — job history
- **`/admin/celery_results/`** — Celery task results, if you want to inspect the underlying task payloads

The Django admin is not the same as the **Admin** page in the SPA — the SPA's Admin page is for high-level configuration; the Django admin is for low-level data operations.

## Backups

There is no in-app backup feature. Back up the database using the standard PostgreSQL/MySQL tooling:

```bash
# Postgres
docker compose exec postgres pg_dump -U $POSTGRES_USER $POSTGRES_DB | gzip > backup-$(date +%F).sql.gz

# Kubernetes
kubectl exec -n cn deploy/postgres -- pg_dump -U cn_user cn_asset_manager | gzip > backup-$(date +%F).sql.gz
```

The Redis broker is **not** a source of truth — Celery results are stored in the database (or the broker, depending on configuration). Losing Redis is recoverable; losing the database is not.

## Audit log

User-editable field changes on assets (criticality, data classification, decommissioned, notes) are recorded in the asset's history tab. There is no global "everything that happened" log in the current version; the Django admin's `django-simple-history` integration provides that view for the model fields it tracks.

## Scaling notes

- The assets list uses pagination; it does not scale to "all assets in the browser" by design. For very large inventories (100k+), narrow with filters and use CSV export to feed downstream systems.
- Discovery is **one account per worker task**. To discover many accounts in parallel, run more Celery workers; the broker will distribute.
- Cost refresh reads the cost APIs once per account per refresh; if you have many accounts, this can take a while and may hit rate limits. The 6-hour default interval is conservative.
