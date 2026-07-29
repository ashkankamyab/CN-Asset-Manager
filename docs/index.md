# CN Asset Manager — Documentation

CN Asset Manager discovers cloud resources across **AWS** and **Azure** accounts, tracks them as an asset inventory with compliance metadata, and surfaces cost data through a web UI.

It is built for compliance-driven inventories (TISAX-style): every asset carries a `data_classification` and a `criticality`, both editable in the UI and preserved across re-discoveries.

## Contents

| Page | What's in it |
|---|---|
| [Architecture](./architecture.md) | System diagram, request paths, data model |
| [Getting Started](./getting-started.md) | Local dev setup, first run, seed data |
| [Configuration](./configuration.md) | Environment variables, OIDC, runtime settings |
| [Deployment: Docker Compose](./deployment-docker-compose.md) | Local / single-host production stack |
| [Deployment: Kubernetes](./deployment-kubernetes.md) | Helm chart reference |
| [Discovery](./discovery.md) | How AWS and Azure discovery work, scheduling, upsert semantics |
| [Authentication](./authentication.md) | Local users and OIDC |
| [Development](./development.md) | Project layout, common tasks, testing, CI |
| [API Reference](./api.md) | REST API surface (DRF) |
| [User Guide: Accounts](./user-guide-accounts.md) | Managing cloud accounts |
| [User Guide: Discovery](./user-guide-discovery.md) | Running and reviewing discovery jobs |
| [User Guide: Assets](./user-guide-assets.md) | Browsing, filtering, bulk-updating assets |
| [User Guide: Exports](./user-guide-exports.md) | CSV exports |
| [User Guide: Administration](./user-guide-administration.md) | Admin settings, users, OIDC config |

## Quick links

- [Repository](https://github.com/ashkmb/CN-Asset-Manager)
- [Container images](https://ghcr.io/ashkmb/cn-asset-manager)
- [Helm chart](https://ghcr.io/ashkmb/cn-asset-manager/charts/cn-asset-manager)
