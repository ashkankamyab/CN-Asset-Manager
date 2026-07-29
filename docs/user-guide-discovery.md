# User Guide — Discovery Jobs

A **Discovery Job** is a single run of a discoverer against a single account. Jobs are visible at **Discovery → Jobs**.

## List view

The list shows the most recent jobs first with columns:

| Column | Meaning |
|---|---|
| `ID` | Short UUID prefix |
| `Account` | The account that was scanned |
| `Status` | `PENDING` / `RUNNING` / `SUCCEEDED` / `FAILED` / `PARTIAL` |
| `Started` | When the worker picked it up (not when it was enqueued) |
| `Duration` | Wall-clock time |
| `Discovered` | Total resources seen |
| `New` | New assets created |
| `Updated` | Existing assets refreshed |
| `Errors` | Number of failed sub-queries |

Filter by account or status; the list auto-refreshes while a job is running.

## Reading a job detail page

```mermaid
flowchart LR
    Top[Header: status, duration, counters]
    Mid[Errors section<br/>if any]
    Bot[Asset delta<br/>new / updated / stale]
    Top --> Mid
    Top --> Bot
```

The page shows:

- **Status & timing**: when it started, finished, total duration
- **Counters**: `total_discovered`, `new_assets`, `updated_assets`, `error_count`
- **Triggered by**: which user (or "scheduled") started the job
- **Errors**: a list of resource types or regions that failed, with the error message. A job in `PARTIAL` status has at least one error here; a job in `SUCCEEDED` status has zero.
- **Recent changes**: a sample of newly-created assets and a sample of updated assets (the full list is on the Assets page)

## Status transitions

```mermaid
stateDiagram-v2
    [*] --> PENDING : Enqueued
    PENDING --> RUNNING : Worker picks up
    RUNNING --> SUCCEEDED : All sub-queries OK
    RUNNING --> PARTIAL : Some sub-queries failed
    RUNNING --> FAILED : Unhandled exception
    PARTIAL --> SUCCEEDED : User marks resolved
    FAILED --> PENDING : User clicks "Retry"
```

`SUCCEEDED`, `PARTIAL`, and `FAILED` are terminal. A `FAILED` job can be retried from the job detail page; this creates a new job with the same target account.

## Running a one-off job

From the Cloud Accounts list or detail page, click **Run Discovery**. The job is identical to a scheduled run; it just bypasses the interval check. You can also kick one off from **Discovery → New Job** with an account picker.

## Stale-resource detection

Assets whose `last_seen_at` is older than the configured threshold (per-account, default 7 days) are flagged in the assets list with a "stale" badge. The stale flag does **not** auto-delete — the asset is preserved for audit. To remove a stale asset, use the Decommission or Hard Delete actions on the asset detail page.

## Common errors

| Error | Cause | Fix |
|---|---|---|
| `AccessDenied: sts:AssumeRole` | The role trust policy doesn't allow the calling principal | Update the role's trust policy in the target account |
| `ExpiredToken` | The IAM user has a session that's older than its max | Refresh the credentials stored on the account |
| `SubscriptionNotFound` | The Azure SP doesn't have access to the subscription | Grant **Reader** on the subscription to the SP |
| `Throttling` | Hitting AWS API rate limits | The discoverer retries with backoff; if it persists, narrow `DISCOVERY_REGIONS` for the account |
| `Cost data unavailable` | The principal doesn't have `ce:GetCostAndUsage` | Add the permission (cost data is optional) |
