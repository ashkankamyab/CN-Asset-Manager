# Authentication

CN Asset Manager supports two authentication backends:

1. **Local** username + password (Django's default auth, with hashed passwords)
2. **OIDC** via [mozilla-django-oidc](https://mozilla-django-oidc.readthedocs.io/) (tested with Microsoft Entra ID, Auth0, Keycloak, Okta)

A user has an `AuthSource` field (`local` / `oidc`) and (if OIDC) a `oidc_iss` + `oidc_sub` that uniquely identifies the upstream identity.

```mermaid
flowchart LR
    U[User] --> L[Login page]
    L -- local creds --> DB[(Django users table)]
    L -- OIDC redirect --> OP[OIDC provider<br/>Entra/Auth0/Keycloak]
    OP -- code --> B[Backend callback]
    B -- exchange code --> OP
    OP -- id_token + claims --> B
    B --> DB
    B -- session --> U
```

## Enabling OIDC

OIDC is configured per-deployment. The **database-backed** settings row in the admin UI takes precedence; the env-var defaults are used as a bootstrap.

### Step 1 — register an OIDC app at the IdP

- **Microsoft Entra ID**: App registrations → New registration → redirect URI `https://<your-host>/oidc/callback/`
- **Keycloak**: Realm → Clients → Create → redirect URI `https://<your-host>/oidc/callback/`
- **Auth0**: Application → Settings → Allowed Callback URLs

Take note of:

- Issuer URL (e.g. `https://login.microsoftonline.com/<tenant>/v2.0`)
- Client ID
- Client secret

### Step 2 — configure the backend

Either set env vars:

```bash
OIDC_ENABLED=True
OIDC_CLIENT_ID=...
OIDC_CLIENT_SECRET=...
OIDC_AUTHORITY_URL=https://login.microsoftonline.com/<tenant>/v2.0
```

…or, in the **Admin → Settings** page, fill in the OIDC fields and save. The DB values win on every request.

### Step 3 — log in

The login page shows a **Login with OIDC** button when `OIDC_ENABLED=True`. Clicking it redirects to the IdP, which returns the user to `/oidc/callback/`. The backend:

1. Verifies the ID token signature against the IdP's JWKS.
2. Looks up an existing user by `(oidc_iss, oidc_sub)`.
3. If none exists, **creates a new user** with username = email and name = the IdP's `name` claim.
4. Signs the user in.

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Login page
    participant OP as OIDC provider
    participant BE as Backend
    participant DB

    U->>FE: click "Login with OIDC"
    FE->>OP: redirect to /authorize
    OP-->>U: login + consent
    U->>OP: credentials
    OP-->>FE: redirect to /oidc/callback/?code=...
    FE->>BE: GET /oidc/callback/
    BE->>OP: POST /token (code)
    OP-->>BE: id_token
    BE->>OP: GET /userinfo (or verify locally)
    OP-->>BE: claims
    BE->>DB: lookup or create user
    DB-->>BE: user
    BE-->>U: session cookie, redirect to dashboard
```

## Password reset

Works for **local** users only (OIDC users reset their password at the IdP). The flow:

```mermaid
sequenceDiagram
    participant U as User
    participant BE as Backend
    participant E as Email

    U->>BE: POST /password_reset/ with email
    BE->>E: send reset link (signed token)
    U->>E: clicks link
    E->>U: opens /reset/<token>/
    U->>BE: new password
    BE->>BE: invalidate all sessions for the user
    BE-->>U: redirect to login
```

Sessions from the same user are invalidated as a side effect of a successful reset, so a leaked password can't be used from a different browser.

## Roles and permissions

There is one role per user: **superuser** flag + Django's `is_staff`. Both gate access to `/admin/` and the Admin UI. There is no per-team RBAC in the current model.

## OIDC claims → user fields

| OIDC claim | User field |
|---|---|
| `email` | `email` (and used as initial `username`) |
| `name` | `first_name` + `last_name` (split on first space) |
| `sub` | `oidc_sub` (stable per IdP) |
| `iss` | `oidc_iss` (the issuer URL configured for the deployment) |

The username can be edited in the admin; it is **not** recomputed on subsequent logins, so renaming a user in the IdP doesn't break their local account.
