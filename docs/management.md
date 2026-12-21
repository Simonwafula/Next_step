# Management console · Sprint 1 (MGT-00)

Open **Management** from the signed-in home menu or the admin console. The page at `/management.html` shows counts from the application database configured for this backend. It does not combine the separate scraped-jobs file and app database. Check which database the live backend actually serves before quoting any total.

## Access and rollout

Only active, verified accounts qualify. Existing administrators keep their current rights. The backend loads a separate JSON object from the server environment, keyed by the account's immutable `users.uuid`. An example using a dummy UUID follows.

```dotenv
MANAGEMENT_ROLES='{"f3c0d696-4211-4c31-b325-47456329719b":"manager"}'
```

Verify the account identity and UUID against the intended database before granting access. Change the private environment configuration and restart all backend workers for changes to take effect. Remove a key to revoke a grant. Reload the dashboard to test the result. Invalid JSON, missing keys and unrecognized roles grant no staff access. An existing admin remains governed by `ADMIN_EMAILS` even if removed from this mapping.

| Account | Inventory and definitions | Duplicate counts and completeness | Existing admin actions |
| --- | --- | --- | --- |
| Administrator via existing admin checks | Yes | Yes | Unchanged |
| manager, analyst, data_quality | Yes | Yes | No |
| viewer, finance | Yes | No | No |
| Ordinary or unverified user | No | No | No |

These are read-only permissions. No new role grants exports, access to candidate or payment records, user management or permission to run ingestion. Employer-specific roles are separate. No new roles are assigned by default. No schema migration is introduced by this feature.

## Architecture

- `GET /api/auth/me` and sign-in responses include `can_view_management` for navigation. Only the API decides access. The management page uses the existing session renewal and logout code.
- `GET /api/management/overview` returns `role`, `generated_at`, `last_seen` and `metrics`. Each metric includes its count, label and definition. Only audit readers receive the duplicate metrics and the `coverage` object. Data comes from a single aggregate SQL statement. There is no client-selected role, raw listing data or user roster in the response.
- The server returns private, non-cacheable results. A failed refresh clears prior results. The UI formats UTC times for Nairobi. A manual refresh recomputes totals. Check query timings on a production-sized snapshot before deciding on caching.
- The job board remains separate from the read-only workspace. Management links on the home and admin pages lead to a responsive overview, data quality section and inline definitions. Future directories should reuse the same visibility and counting rules.

## Metric dictionary and audit

| Metric | Source and rule |
| --- | --- |
| Companies recorded | All organization IDs, including placeholders and organizations with no postings. This is a record count. Names are not merged automatically. |
| Companies hiring | Distinct linked organization IDs with a usable name and at least one active vacancy. |
| Registered employers | Employer accounts linked to an organization, whether verified or unverified. These overlap with recorded companies. Do not add the two metrics. |
| Active roles | Distinct trimmed, lowercased canonical titles among active vacancies. Raw titles and role families are separate concepts. |
| Indexed postings | All job_post rows, including inactive listings and duplicates. |
| Merged duplicates | Exclude a row only if job_dedupe_map marks it merged into a different job. A self-reference is the primary record. |
| Possible duplicates | Pending mappings to a different job. Keep them in inventory until confirmed. |
| Active and inactive | Partition all retained rows using is_active. Check that active + inactive + merged = indexed. An inactive posting may have been moderated. Activity flags do not prove an employer is still accepting applications. |
| Data coverage | Denominator is active vacancies. Count a named company, a standardized title, a city or region, and a positive stored salary bound independently. Missing = active − present. Empty denominator returns null, displayed as a dash. |
| Freshness | Latest observation is max(job_post.last_seen) across all records. Report generation time is separate. Neither timestamp is a publication date. |

Names and place fields skip blanks and the placeholders unknown, unknown company, unspecified, n/a and none. A country-only location is insufficient. Salary coverage measures stored positive bounds, without estimating a value or comparing currencies. Counts use the catalogue's current state. Historical active inventory requires snapshots or change events.

### Read-only SQLite preflight

Use an existing consistent SQLite backup of the database used by the application. Run from the repository root using a Python environment with the project dependencies.

```bash
PYTHONPATH=backend python -m app.management_audit /path/to/catalogue-snapshot.sqlite
```

This opens the supplied file in SQLite read-only mode. It never creates a missing database, starts the web app or applies migrations. Missing tables and columns appear in `missing_schema` and cause exit code 2. Treat schema gaps separately from empty data. The report contains aggregate values only. Keep real snapshots and output outside the repository.

For a rollout, confirm the database source, reconcile duplicate counts, compare the named employer and standardized title totals against independent SQL, and record the observation timestamp and response time. Check access with a manager, an ordinary account and an administrator. Remove staff grants and restart the backend to disable staff access. Follow the deployment runbook for application rollback.

### Verification

From the repository root in a test environment with Chrome, run:

```bash
export DATABASE_URL=sqlite:// APP_ENV=dev NEXTSTEP_DISABLE_TRANSFORMERS=1 PYTHONPATH=backend
ruff check backend
ruff format --check backend
python -m pytest -q backend/tests
node backend/tests/seeker_flows.cjs
python backend/tests/management_browser.py
python backend/tests/seeker_browser.py
```

The reconciliation fixture has six postings, one confirmed merge, one pending duplicate, one inactive vacancy and four active vacancies. It expects three recorded organizations, one named hiring organization, one employer account and one normalized active role. These are test data only.

## Next increment

MGT-01 adds a paginated company directory and profiles. Preserve organizations with zero postings, distinguish captured companies from registered employers, and reconcile filtered vacancy counts with this report. Profile editing, merges and exports need dedicated permissions and an audit trail before release.

## Sprint evidence

[Browser and API checks](https://github.com/Simonwafula/Next_step/actions/runs/50857525339) include [temporary desktop and mobile screenshots](https://github.com/Simonwafula/Next_step/actions/runs/50857525339/artifacts/17460714253) with a synthetic manager and one synthetic vacancy. Set `MANAGEMENT_PREVIEW_DIR` to a local output directory when running the browser check to regenerate these images.

[SQLite preflight](https://github.com/Simonwafula/Next_step/actions/runs/50857314568) reconciled 100,000 synthetic records split evenly between active and inactive postings. The test uses narrow rows and a single company. Its runtime is not an estimate for production. No live counts have been collected.
