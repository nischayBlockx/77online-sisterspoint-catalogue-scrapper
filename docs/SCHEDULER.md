# Scheduled refresh (3x a day)

Workflow: `.github/workflows/refresh-suppliers.yml`. It runs at 07:00, 13:00 and 19:00 UTC (and on demand via
Actions -> Refresh supplier catalogues -> Run workflow). One job per supplier: Sisters Point, Hailys, Zabaione.
Each job scrapes fresh, adds the lot columns (Hailys, Zabaione), checks the result, keeps the xlsx as a workflow
artifact for 14 days and, if configured, overwrites the "latest" file in Google Drive.

GitHub only runs scheduled workflows from the **default branch**, so merge this branch into `main`.

## Repository secrets (Settings -> Secrets and variables -> Actions)

| Secret | Value |
|---|---|
| `SP_USERNAME`, `SP_PASSWORD` | Sisters Point B2B login (preferred, does not expire). Or `SP_COOKIE` = Cookie header |
| `HAILYS_COOKIE` | Full `Cookie:` header after logging in at shop.hailys-fashion.com |
| `ZABAIONE_COOKIE` | Full `Cookie:` header after logging in at shop.zabaione.de |
| `GDRIVE_SA_JSON` | Google service-account key (JSON) |
| `GDRIVE_FOLDER_ID` | Folder ID in a **Shared Drive** where the service account is a member (a plain My Drive folder rejects new files from service accounts) |

Cookies expire. When one does, the check step fails that supplier's job (too few styles), nothing is uploaded and
the old Drive file stays. Paste a fresh cookie into the secret and re-run.

Dashboard: if secret `DASHBOARD_API_KEY` is set, each job also POSTs its final xlsx to `https://buyer.77online.workers.dev/api/import/sheets?supplier=<name>&filename=<file>` with `Authorization: Bearer <key>`.

Dashboard upload: after the check, each file is POSTed to the dashboard import API (secret `SUPPLIER_UPLOAD_TOKEN`; supplier IDs are the `dash_id` values in the workflow, they must match the Import page).

Drive file names: `SistersPoint_catalogue_latest.xlsx`, `Hailys_catalogue_latest.xlsx`, `Zabaione_catalogue_latest.xlsx`.
The sheets contain the wholesale price: keep the Drive folder private.
