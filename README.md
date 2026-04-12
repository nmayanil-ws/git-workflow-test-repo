# Component Version Tracker

A cross-repository versioning system that automatically logs component releases to a central Google Sheet whenever code is merged into `main`.

---

## Architecture

```
┌──────────────┐   merge to main   ┌───────────────────┐   Google Sheets API   ┌─────────────────────┐
│  Repo A      │ ───────────────── │  GitHub Action     │ ────────────────────▶ │  Master Version     │
│  Repo B      │                   │  (version-tracker) │                       │  Sheet              │
│  Repo C      │                   └───────────────────┘                       │                     │
│  ...         │                          │                                     │  ┌─Config tab──────┐│
└──────────────┘                          │ reads                               │  │ System ver: 2.0 ││
                                          ▼                                     │  └─────────────────┘│
                                    component.yaml                              │  ┌─v2.0 tab────────┐│
                                    ┌──────────────┐                            │  │ Component | Repo ││
                                    │ name: Auth   │                            │  │ Auth Svc  | ... ││
                                    │ version: 3.1 │                            │  │ API GW    | ... ││
                                    └──────────────┘                            │  └─────────────────┘│
                                                                                │  ┌─v1.0 tab────────┐│
                                                                                │  │ (historical)    ││
                                                                                │  └─────────────────┘│
                                                                                └─────────────────────┘
```

**Flow:**
1. Developer merges a PR into `main` on any participating repo.
2. The GitHub Action reads `component.yaml` from that repo.
3. It authenticates with the Google Sheet via a service account.
4. It reads the **current system version** from the `Config` tab.
5. It finds (or creates) the tab for that system version (e.g. `v2.0`).
6. It **appends** a new row for the component — every merge gets its own entry, preserving full history.

---

## Setup (One-Time)

### 1. Create the Google Sheet

1. Create a new Google Sheet. Copy the **Sheet ID** from the URL:
   ```
   https://docs.google.com/spreadsheets/d/<THIS_IS_THE_SHEET_ID>/edit
   ```

2. Create a tab named **`Config`** with this layout:

   |   | A              | B     |
   |---|----------------|-------|
   | 1 | System Version | 2.0   |

   Update cell `B1` whenever you start a new system version.

3. (Optional) Create an initial version tab named `v2.0` with headers:

   | Component Name | Repo Name | Component Version | Timestamp (UTC) | Changes |
   |---------------|-----------|-------------------|-----------------|---------|

   The action will auto-create this tab if it doesn't exist.

---

### 2. Create a Google Service Account

1. Go to [Google Cloud Console → IAM → Service Accounts](https://console.cloud.google.com/iam-admin/serviceaccounts).
2. Create a service account (e.g. `version-tracker@your-project.iam.gserviceaccount.com`).
3. Create a **JSON key** and download it.
4. **Share the Google Sheet** with the service account email (give it **Editor** access).

---

### 3. Add Secrets to GitHub

Add these as **Organization secrets** (so all repos share them) or as repo-level secrets:

| Secret Name                    | Value                                  |
|-------------------------------|----------------------------------------|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | The full JSON key file contents         |
| `VERSION_SHEET_ID`            | The Sheet ID from step 1               |

---

### 4. Add Files to Each Repo

Copy these into every participating repository:

```
your-repo/
├── component.yaml                          ← edit name + version
├── .github/
│   ├── workflows/
│   │   └── version-tracker.yml             ← the action
│   └── scripts/
│       └── update_version_sheet.py         ← the sheet updater
```

Edit `component.yaml` in each repo:

```yaml
name: Auth Service       # unique name for this component
version: 3.1.0           # current component version
```

---

## Day-to-Day Usage

### Normal merge flow
1. Update `component.yaml` → bump `version` if this is a release.
2. Merge your PR into `main`.
3. The action runs automatically and updates the sheet.

### Bumping the system version
1. Open the Google Sheet → `Config` tab.
2. Change cell `B1` from `2.0` to `3.0` (or whatever the new version is).
3. The next merge on **any** repo will auto-create a `v3.0` tab and start logging there.
4. Old tabs (`v2.0`, `v1.0`) remain as historical records.

### Checking the current state
Open the Google Sheet and look at the tab for the current system version. Each row is a merge event — you'll see the full history of component version changes within that system release.

---

## Sheet Structure Example

**Config tab:**

| A              | B   |
|----------------|-----|
| System Version | 2.0 |

**v2.0 tab:**

| Component Name | Repo Name         | Component Version | Timestamp (UTC)      | Changes                        |
|---------------|--------------------|-------------------|----------------------|--------------------------------|
| Auth Service  | acme/auth-service  | 3.0.0             | 2026-04-08 11:20:00  | feat: add SSO support          |
| API Gateway   | acme/api-gateway   | 2.4.0             | 2026-04-09 16:45:00  | refactor: middleware chain     |
| Auth Service  | acme/auth-service  | 3.1.0             | 2026-04-12 10:30:00  | feat: add OAuth2 PKCE support  |
| API Gateway   | acme/api-gateway   | 2.4.1             | 2026-04-11 14:15:00  | fix: rate limiter race cond    |
| Dashboard UI  | acme/dashboard     | 1.8.0             | 2026-04-10 09:00:00  | feat: dark mode; fix: charts   |

**v1.0 tab (historical):**

| Component Name | Repo Name         | Component Version | Timestamp (UTC)      | Changes                  |
|---------------|--------------------|-------------------|----------------------|--------------------------|
| Auth Service  | acme/auth-service  | 1.0.0             | 2025-06-01 12:00:00  | initial release          |
| API Gateway   | acme/api-gateway   | 1.0.0             | 2025-06-01 12:00:00  | initial release          |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Config tab not found` | Create a tab named exactly `Config` in the sheet |
| `System version is empty` | Put the version number in cell `B1` of Config |
| `403 / permission denied` | Share the sheet with the service account email as **Editor** |
| `component.yaml not found` | Add `component.yaml` to the repo root |
| Action doesn't trigger | Verify the branch is `main` and the workflow file is on `main` |
