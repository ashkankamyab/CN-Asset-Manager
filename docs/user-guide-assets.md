# User Guide — Assets

The **Assets** page is the heart of the tool. It shows every cloud resource CN Asset Manager has discovered, with filters, bulk actions, and per-asset detail pages.

## List view

```mermaid
flowchart LR
    F[Filter bar] --> T[Table]
    T --> R[Row click → detail]
    F --> Bulk[Bulk actions]
```

### Filters

The filter bar is sticky. Available filters:

| Filter | Type | Notes |
|---|---|---|
| `Cloud Provider` | Multi-select | `AWS`, `Azure` |
| `Account` | Multi-select | The list of active `CloudAccount`s |
| `Region` | Multi-select | Populated from the selected accounts |
| `Service Type` | Multi-select | e.g. `EC2`, `RDS`, `S3`, `STORAGE_ACCOUNT` |
| `Status` | Multi-select | `RUNNING`, `STOPPED`, `ACTIVE`, etc. |
| `Criticality` | Multi-select | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `Data Classification` | Multi-select | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED_EXTERNAL` |
| `Environment` | Multi-select | Inherited from the parent account |
| `Decommissioned` | Tri-state | `Exclude` (default), `Include`, `Only` |
| `Stale` | Boolean | Surfaces assets not seen in the configured threshold |
| `Search` | Free text | Matches `name`, `cloud_resource_id`, `tags` |

Filters are reflected in the URL — bookmark or share a filter set.

### Bulk actions

Select one or more rows and choose:

- **Set criticality** — change `criticality` for the selected assets in one update
- **Set data classification** — same for `data_classification`
- **Decommission** — soft-delete; sets `decommissioned=true, decommissioned_at=now`
- **Re-commission** — undo a previous decommission
- **Add note** — append to `notes` (preserves existing notes)
- **Add tag** — set a key/value tag on the assets (does **not** affect cloud-side tags; the local `tags` field is a CN Asset Manager annotation)
- **Export to CSV** — downloads the current filtered set

Bulk actions do not trigger a re-discovery and do not modify any cloud-side resource. They're bookkeeping.

## Detail page

```mermaid
flowchart LR
    Head[Header: name, asset_id, status, last seen]
    Side[Sidebar: classification, criticality, account, region]
    Body[Tabs: Overview / Tags / Metadata / Relationships / History]
    Head --> Body
    Side --> Body
```

The page shows:

- **Cloud-side facts** (read-only, refreshed on each discovery): `cloud_resource_id`, `cloud_resource_identifier`, `service_type`, `status`, `cloud_region`, `tags`, `metadata`, `ip_addresses`, `dns_names`, `url`
- **User-editable fields** (preserved across discoveries): `data_classification`, `criticality`, `notes`, `decommissioned`
- **Audit trail** in the **History** tab — every change to user-editable fields, with timestamp and (if available) the user who made the change
- **Relationships** in the **Relationships** tab — explicit user-declared links between this asset and others (e.g. "this Lambda writes to this S3 bucket"). Auto-discovered relationships are a future feature.

## Editing

Click any user-editable field to edit inline. Changes are saved immediately and recorded in the History tab. Re-discoveries do **not** undo these changes.

## Decommissioning

Decommissioning is a **soft delete**:

- The asset disappears from the default list view (use the `decommissioned=Include` filter to see them)
- The asset is preserved in the database for audit
- The asset's row is excluded from the default CSV export
- Cloud-side resources are **not** touched

To **permanently delete** an asset (and remove it from the database), use the **Hard delete** button on the detail page. This is irreversible.

## Notes

The `notes` field is a free-text Markdown field. Use it for:

- Why this asset was tagged as CRITICAL
- Link to the runbook for the service
- Out-of-band knowledge ("this RDS is the master for a legacy replication pair that the discoverer can't see")

Notes are preserved on re-discovery.
