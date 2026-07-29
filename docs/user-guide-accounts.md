# User Guide — Cloud Accounts

A **Cloud Account** represents one AWS or Azure account (or subscription) that CN Asset Manager can discover. Accounts hold credentials (encrypted at rest), the environment tag, the default data classification, and the discovery schedule.

## Page anatomy

```mermaid
flowchart LR
    L[Cloud Accounts list] --> D[Detail]
    L --> Add[Add Account]
    D --> Test[Test Connection]
    D --> Run[Run Discovery]
    D --> Edit[Edit]
    D --> Del[Delete]
```

## Adding an account

1. **Cloud Accounts → Add Account**
2. Fill in:

   | Field | Notes |
   |---|---|
   | `name` | Free-text label, e.g. `acme-prod-eu` |
   | `cloud_provider` | `AWS` or `AZURE` |
   | `environment` | `PRODUCTION` / `STAGING` / `DEVELOPMENT` / `SHARED` — drives default criticality |
   | `default_data_classification` | Applied to new assets that don't have a tag-derived value |
   | `discovery_interval_hours` | `0` = manual only, otherwise 1/6/12/24 are typical |
   | `credentials` | JSON, see below |

3. **Save**, then **Test Connection** to verify before any discovery runs.

### AWS credentials

```json
{
  "role_arn": "arn:aws:iam::123456789012:role/CNAssetManager-ReadOnly",
  "external_id": "optional-external-id",
  "aws_access_key_id": "AKIA...",
  "aws_secret_access_key": "..."
}
```

`role_arn` is the role CN Asset Manager will **assume** in the target account. The access key/secret pair is the principal in the management account that has `sts:AssumeRole` permission on that role.

If you're scanning only the management account (single-account deployments), `role_arn` can be omitted and the access key/secret pair is used directly.

### Azure credentials

```json
{
  "tenant_id": "...",
  "client_id": "...",
  "client_secret": "...",
  "subscription_ids": ["sub-id-1", "sub-id-2"]
}
```

`subscription_ids` is optional — if omitted, the discoverer queries all subscriptions the SP can see.

## Testing the connection

**Test Connection** does the equivalent of the first step of discovery (a `GetCallerIdentity` / Resource Graph ping) without writing anything to the database. It returns:

- ✅ `ok=true` plus the list of regions the principal can see
- ❌ `ok=false` plus the error message (network, expired credentials, wrong role trust, etc.)

Always test before running discovery on a new account.

## Running discovery

**Run Discovery** on the account detail page enqueues a job. You'll be redirected to the [Discovery job detail page](./user-guide-discovery.md#reading-a-job-detail-page) where you can watch progress.

## Editing

You can change the `name`, `environment`, `default_data_classification`, and `discovery_interval_hours` at any time. Changes to credentials require **Test Connection** to be re-run before the next discovery.

## Deleting

Delete is a **soft delete**: `is_active` is set to `false` and the account disappears from the active list. Existing assets and past discovery jobs are preserved. To re-activate, edit the row in the Django admin and flip `is_active` back to `true`.

## Bulk actions

From the Cloud Accounts list, you can:

- Set `default_data_classification` on multiple accounts at once
- Set `discovery_interval_hours` on multiple accounts at once
- Deactivate (soft-delete) multiple accounts

The bulk-action API is the same `POST /api/accounts/bulk-update/` the assets list uses; see [API Reference](./api.md#assets).
