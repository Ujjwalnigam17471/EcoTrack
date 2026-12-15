# EcoTrack

EcoTrack is a Streamlit application for community waste pickup, collection operations, missed-pickup follow-up, and recycling administration.

## Problem and solution

Community pickup operations need a reliable way to coordinate locations, routes, workers, scheduled collections, waste weights, missed pickups, escalations, and recycling partners. EcoTrack keeps these records together in one local SQLite database and provides operational screens and reports over the recorded data.

## Features

- Admin dashboard with date filters, live operational metrics, charts, recent activity, and escalation alerts.
- Areas, pickup locations, routes, workers, collection schedules, waste categories, and collection records.
- Missed-pickup reporting, search and filters, status tracking, and assigned-worker restrictions.
- Escalations assigned to active Admin or Supervisor accounts, with priority and resolution history.
- Recycling partner directory and recyclable waste dispatch records with quantity and stock validation.
- Daily, weekly, and monthly collection reports; area, worker, category, missed-pickup, escalation, and recycling views.
- Validated Excel import for pickup locations, workers, and recycling partners; Excel report downloads.
- PBKDF2-HMAC password hashing, compatibility upgrade from the existing SHA-256 password hashes on successful login, and Admin/Supervisor/Worker page access.

## Technology

- Python and Streamlit
- SQLite with foreign-key enforcement
- Pandas, Matplotlib, and openpyxl for analytics and Excel files

## Database

The application uses the single database at `database/ecotrack.db`, configured through `config.py`. The schema is in `database/schema.sql` and contains the existing 15 tables: `Areas`, `Pickup_Locations`, `Routes`, `Route_Pickups`, `Workers`, `Schedules`, `Schedule_Pickups`, `Collection_Records`, `Waste_Categories`, `Waste_Weights`, `Missed_Pickups`, `Escalations`, `Recycling_Partners`, `Recycling_Records`, and `Users`.

The application does not replace the database at startup. Schema initialization uses `CREATE TABLE IF NOT EXISTS` and does not delete existing records. The existing tables and columns were preserved; three additive indexes were applied idempotently, with no row-count changes. Keep the local database backed up before manually changing schema or data.

## Installation

From the project directory in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell prevents environment activation, run the commands using the virtual-environment interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run EcoTrack

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Streamlit opens the local application in a browser. The sign-in screen is the only available screen before authentication. After sign-in, the sidebar shows only the pages permitted for the account's role.

## Admin login and user setup

The existing database contains the initial `admin` account and sample records. Its password is not stored in the repository; use the password already configured for that account. EcoTrack also creates a separate demo Supervisor account when the app starts if the username is not already present:

- Username: `demo`
- Password: `EcoTrackDemo1!`

The demo credentials are displayed on the sign-in screen and provide Supervisor access. This account is for local demonstrations only; deactivate it before exposing the app beyond a trusted local environment. Existing accounts, including `admin`, are not changed. On a successful login, the legacy SHA-256 password hash of the initial Admin account is upgraded to PBKDF2-HMAC. Create or deactivate additional accounts from **User Management** after signing in as an Admin.

Worker accounts must be linked to an active worker record. Workers can see only their assigned schedules, collection activity, and missed pickups. Admin and Supervisor accounts can manage operational records; only Admin accounts can manage users.

## Module guide

1. **Dashboard** — date-filtered operations summary and charts; Workers see their assigned schedules and activity only.
2. **Areas Management** — add, update, and activate/deactivate service areas.
3. **Pickup Locations** — manage locations and their area associations.
4. **Route Management** — create routes and order pickup locations.
5. **Worker Management** — maintain worker records and status.
6. **Collection Scheduling** — schedule an active route and worker.
7. **Waste Collection Records** — record completed or partially completed pickups and category weights; reschedule pending pickups without creating duplicate collection records.
8. **Waste Categories and Weights** — manage waste classifications; enter weights on the collection-record screen.
9. **Missed Pickup Management** — report eligible scheduled pickups, review history, filter records, and track resolution.
10. **Escalation Management** — assign unresolved missed pickups, update corrective actions and priorities, and preserve resolution history.
11. **Recycling Partner Management** — maintain partner contacts and accepted recyclable categories.
12. **Recycling Records** — record dispatch quantities and partner responses against available recyclable stock.
13. **Reports and Analytics** — date-filtered operational reports and charts.
14. **Excel Import and Export** — preview and validate imports before transactional insertion; download reports.
15. **User Management** — Admin-only account creation and activation controls.

## Excel formats

Uploads must be `.xlsx` workbooks with exactly one worksheet. Column names are case-insensitive; required columns are:

- **Pickup locations:** `area_name`, `pickup_name`, `address`, `location_type`
- **Workers:** `worker_name`, `phone`, `shift` (`Morning`, `Afternoon`, or `Night`)
- **Recycling partners:** `partner_name`, `contact_person`, `phone`, `address`, `accepted_categories` (comma-separated recyclable category names)

The import screen reports invalid rows and prevents insertion until validation succeeds. Imports never delete existing records and commit as a single transaction.

## Tests and verification

Tests use temporary databases and do not write to the project database:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Verify the configured database schema and foreign keys with:

```powershell
.\.venv\Scripts\python.exe database\verify_db.py
```

## Limitations and future work

- Password recovery is not available in the UI. If the existing Admin password is unknown, arrange an authorized recovery before creating additional users.
- This is a local Streamlit application with a local SQLite database; it is intended for a trusted, single-operator environment rather than internet-facing multi-tenant deployment.
- Excel data is validated against the current database, so referenced areas and categories must already exist.
- The database schema is intentionally preserved; schema-level audit history and more granular per-action permissions would require a separately reviewed migration.
