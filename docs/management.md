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

These are read-only permissions. No new role grants exports, access to candidate or payment records, user management or permission to run ingestion. Employer-specific roles are separate. No new roles are assigned by default. The company directory has separate read permissions, described in Sprint 2 below. No schema migration is introduced by this feature.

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

## Sprint 1 evidence

[Browser and API checks](https://github.com/Simonwafula/Next_step/actions/runs/50857525339) include [temporary desktop and mobile screenshots](https://github.com/Simonwafula/Next_step/actions/runs/50857525339/artifacts/17460714253) with a synthetic manager and one synthetic vacancy. Set `MANAGEMENT_PREVIEW_DIR` to a local output directory when running the browser check to regenerate these images.

[SQLite preflight](https://github.com/Simonwafula/Next_step/actions/runs/50857314568) reconciled 100,000 synthetic records split evenly between active and inactive postings. The test uses narrow rows and a single company. Its runtime is not an estimate for production. See the [31 December PostgreSQL reconciliation](ops-29-review.md#management-directories) for application counts.

## Company directory · Sprint 2 (MGT-01)

Choose **Companies** in the management navigation, or **Browse** under Companies recorded, Companies hiring or Registered employers. Opening a profile preserves the directory filters and page in the URL fragment. The company name, industry and location boxes use literal substring searches. The company verification filter checks the organization record. Employer account verification is shown separately on the profile.

### Access

The API checks each request against the verified account. Administrators, managers, data analysts and data quality officers may read the directory. Finance and viewer accounts keep overview-only access. Only administrators see the employer plan. No change to editing, merging, verification, billing or export permissions. The responses contain no recruiter contacts, account users, payment records or applicant data.

### Counting rules

- **All companies** includes every organization record, even placeholders and records without vacancies. **Companies hiring** requires a known name and an active retained vacancy. **Registered employers** requires a linked employer account. A registered employer can also be hiring.
- Retain all postings except confirmed duplicate rows pointing to a different posting. A named organization can have more than one record in the catalogue. The directory preserves those IDs. Records without a linked organization appear in the overview reconciliation and the vacancy inventory.
- With filters cleared, directory active totals plus unlinked active postings equal the overview active total. Directory all-time totals plus unlinked retained postings equal indexed postings minus merged duplicates. Counts come from the current database, so use a stable snapshot for reconciliation.
- A location filter finds organizations with at least one matching retained vacancy, including historical postings. The result still shows all locations in company totals. Job location is not inferred to be the employer's headquarters.
- First and last observations use retained job posting timestamps. The 12-month chart counts postings by month first seen, in UTC. Months without matching records display zero. The current month is partial. This does not measure hires or historical open inventory.
- Each breakdown counts distinct retained postings by recorded label, limited to five labels per category. Roles use the normalized title if available and the advertised title otherwise. Multiple skills can appear on a single posting.
- The vacancy list separates active and inactive records, newest discovery first. A validated posting URL opens the original listing without creating an application event. Pay is shown per advert with the supplied currency when available. No annualization or conversion is performed.

### API

All paths below are relative to `/api/management` and return private, non-cacheable data.

| Request | Behavior |
| --- | --- |
| `GET /overview` | Provides `can_view_companies`. Audit readers also receive `unlinked.total` and `unlinked.active`. |
| `GET /companies` | Accepts `q`, `sector`, `location`, `verified`, `group` (all, hiring, registered, captured, no_active) and `sort` (active, total, name, recent). |
| `GET /companies/{id}` | Returns a single organization, employer status, summary counts, observation dates, history and five breakdowns. |
| `GET /companies/{id}/vacancies` | Accepts `state` (all, active, inactive). Unknown organization IDs return 404. |

Both lists accept `limit` from 1 to 100 and nonnegative `offset`. Results include `items`, `total`, `offset` and `limit`. A final ID tie-breaker stabilizes pagination. No migration or additional package is required.

### Sprint 2 verification

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50860038111) exercised Chrome at 320, 390, 768, 1024 and 1440 pixels with 18 synthetic organizations, including one with no postings. [Temporary previews](https://github.com/Simonwafula/Next_step/actions/runs/50860041408/artifacts/17462343443) show the overview, a filtered directory and a company profile at desktop and mobile widths. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50859932707) used SQLite, 1,001 companies and 100,000 narrow synthetic postings. Recheck performance on an actual snapshot before rollout.

## Vacancy inventory · Sprint 3 (MGT-02)

Select **Vacancies** or use **Browse** on an overview count. Missing values on the data quality panel link to the affected active vacancies. Select a title to see the advert, or **Inspect** from a company profile. **Vacancy inventory** above the advert restores the list and its filters. The same verified directory readers as in Sprint 2 have access. The overview advertises this with `can_view_catalogue`. The API enforces access on each request.

### Reading the inventory

- The default list retains both active and inactive vacancies. The indexed view also contains confirmed merges. A possible duplicate stays in demand totals until confirmed. Follow a duplicate reference to inspect the matching posting.
- Active describes the tracking flag in the database. No employer closing date is inferred. The inclusive date filters use the UTC date first seen. Display dates are in Nairobi time.
- Missing company includes unnamed and placeholder organizations. Unlinked means there is no matching organization record. A raw location may be displayed even when city and region are both missing.
- Advertised pay requires at least one positive bound. Check the original advert for pay period and currency. Experience is the extracted number of years, which may be missing even where the advert mentions experience.
- The detail page displays original and cleaned text as plain text. Adverts can contain contact information. Treat them as staff data. Separate validated source and application links go directly to the external pages without recording a seeker application event.

### Requests

`GET /api/management/vacancies` returns a page in descending first seen and ID order. Use `limit` from 1 to 100 and nonnegative `offset`. `GET /api/management/vacancies/{id}` returns one posting or 404. Both responses are private and disable caching.

| Filter | Matching rule |
| --- | --- |
| `state` | retained, active, inactive, indexed, pending or merged |
| `missing` | company, role, place, salary, any of those four, or unlinked |
| `q` | Literal substring in title, standardized role, company, descriptions, requirements, education or linked skills |
| `location`, `sector`, `source`, `seniority` | Substring in recorded fields |
| `title`, `years` | Exact standardized role or exact extracted experience in years |
| `paid`, `currency` | Presence of advertised pay and exact currency code |
| `since`, `until` | Inclusive first observation days in YYYY-MM-DD format |

Add `--directories` to the SQLite preflight command above to include directory tables and columns. The default preflight still checks the overview independently. Verify counts using a consistent snapshot of the application database before rollout.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50970703625) verified 657 backend tests (25 warnings), Ruff, Node and the management and seeker browser journeys. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50970739084) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

## Roles and occupations · Sprint 3 (MGT-03)

Open **Roles & occupations** from the sidebar, **Browse** under Active roles, or the demand link on a retained advert with a standardized role. Search for an advertised or standardized title, narrow the results by family and select a role. A company name opens its profile. The active, all and pay links open the corresponding vacancies. Use browser Back to return to the profile. Related roles open other profiles.

### Interpreting the numbers

- A role is a standardized occupation in the job catalogue. Account permissions are managed separately. Verified administrators, managers, analysts and data quality officers can read both directories. Finance and viewer accounts see aggregate overview metrics.
- The default list includes each standardized title with at least one active retained vacancy, using the overview rules for case, outer spaces and placeholders. Multiple family labels can occur for the same normalized title. Matching an advertised title or family selects the entire occupation. Only roles with retained postings appear.
- Check the default list total against **Active roles**. The sum of active vacancies across all roles equals active vacancies with a standardized title. Inspect missing titles using the link under the search form. Pending duplicates remain until a merge is confirmed.
- Companies hiring counts distinct named organizations with active vacancies for that role. The profile shows the top ten, ordered by active demand. The entry level percentage divides active postings marked Entry, Entry Level, Entry-Level or Junior by all active vacancies in the occupation. Missing seniority stays in the denominator. No active vacancies yields an empty percentage.
- The chart counts first observations of retained postings over the last 12 calendar months in UTC. The current month is partial. These counts measure adverts and do not establish hiring outcomes.
- Breakdowns use distinct postings across all dates. Each lists the five most frequent recorded labels except pay, which covers all currencies with a positive salary bound. Pay links show individual adverts because the source data lacks consistent pay periods. Experience uses extracted whole years from 0 to 99. A recorded city takes precedence over its region.
- Related roles use the five highest stored similarity scores across either direction of a title pair. Repeated pairs collapse to the highest score. The current role and occupations without retained postings are excluded. An empty list indicates no matching relationship in this catalogue.

### Requests

`GET /api/management/roles` accepts `q`, `family`, `state` (active, all, historical), `sort` (active, total, employers, title), `limit` (1–100) and `offset` (nonnegative). Historical selects roles with zero active vacancies. The list returns the lowest retained title ID for each group. `GET /api/management/roles/{title_id}` resolves a title variant to its complete group and returns 404 for missing groups. Both use the directory permission check and private, non-cacheable responses.

Run the SQLite preflight with `--directories` on a consistent application snapshot. It includes `title_adjacency` in the directory schema check. No new package or migration is needed.

[Temporary desktop and mobile screenshots](https://github.com/Simonwafula/Next_step/actions/runs/50971882970/artifacts/17511665178) show synthetic data. The browser checks cover widths of 320, 390, 768, 1024 and 1440 pixels. The scale fixture covered 101 occupations. The sampled role had 991 retained vacancies, including 496 active vacancies. The linked filtered inventory returned the same active total.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50971882970) verified 662 backend tests (25 warnings), dependency checks, Ruff, Node and management and seeker journeys in Chrome. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50972017255) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

## Skills and qualifications · Sprint 4 (MGT-04)

In **Skills & qualifications**, choose Skills or Qualifications, enter a name if needed and select **Search**. The list defaults to requirements on active postings. Sort by demand, hiring companies, active roles, all time volume or name. A role profile also links to its recorded skills and qualifications.

Select a label to inspect active and historical demand. The chart covers 12 UTC calendar months of first observations, including the partial current month. Company names open company profiles. A role or a second requirement opens the active postings matching both conditions. The back link restores search filters and pagination.

### Counting rules

- A skill comes from the linked skills table. A qualification is the recorded education field on the posting. The report makes no inference about specific certificates, equivalence or mandatory criteria. Incomplete extraction may reduce counts.
- Labels ignore case and surrounding spaces. Blanks and common placeholders are excluded. Each retained posting counts once per label, including when skill links repeat. A posting may contribute to many skills. Adding the skills together can overcount vacancies.
- Employer counts use distinct named company records and role counts use distinct standardized titles, both for active postings. Breakdowns show the five most frequent labels on active postings. Paired skills share an advert. The selected skill is excluded from its own list of pairs.
- All verified directory readers can access this page. It uses existing data without a new dependency or schema change.

### Requests

`GET /api/management/requirements` accepts `kind` (skill or education), `q`, `state` (active, all, historical), `sort` (active, total, employers, roles, name), `limit` (1–100) and nonnegative `offset`. Historical selects labels without active postings. `GET /api/management/requirements/profile` accepts `kind` and an exact `name`. Missing records return 404. The inventory supports exact `skill`, `also_skill` and `education` filters and combines them with all other filters.

The [full suite](https://github.com/Simonwafula/Next_step/actions/runs/50973107465) passed 666 tests with 25 warnings and both browser journeys. That run flagged formatting in a browser assertion. The final run below verified the correction. [Temporary screenshots](https://github.com/Simonwafula/Next_step/actions/runs/50973244255/artifacts/17510932901) use synthetic data.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50973244255) verified 29 management tests, Ruff, Node and the Chrome management journey. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50973210712) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

## Labour market indicators · Sprint 4 (MGT-05)

Open **Labour market** to compare the last three complete UTC calendar months with the three immediately before them. Choose a different period length from one to six months or set the last month of the comparison. Select **Compare periods** to apply the settings. **Reset** returns to the latest completed three months.

The report measures adverts first observed by NextStep. Current tracking status does not affect the result. Confirmed duplicate merges are excluded. Later catalogue corrections can change a past result. Changes in source coverage, collection frequency, extraction quality and the number of days per month can all affect comparisons. These figures cannot establish national employment, jobs filled or how many roles were open on a past date.

### Reading the report

- The six cards show new adverts, distinct named companies, distinct standardized occupations and the shares of adverts with positive salary bounds, entry level seniority and a standardized role. Entry level includes junior roles. Each share uses all retained adverts in its own period, including records with missing fields.
- A dash indicates an undefined share. A zero baseline suppresses relative growth. Absolute changes use recent count minus previous count. A warning highlights empty periods.
- Monthly observations cover the 12 completed months ending with the selected month. A zero means the current catalogue has no matching observations for that month. Check collection coverage before concluding that hiring stopped.
- Category tables show up to five roles, skills, qualifications, sectors, locations and sources each. **Most adverts** orders by recent volume. **Largest increases** and **Largest decreases** use signed changes in distinct advert counts, including categories present in just one period. A single advert may carry several skills. Locations prefer a recorded city and fall back to the region.
- Select a period link to inspect its postings. Positive role, skill and qualification counts link to the exact supporting inventory. These links preserve the city or county, company sector and listing source filters. The inventory uses the same date boundaries and duplicate policy. Browser Back returns to the selected comparison.

### API and verification

`GET /api/management/market` accepts `through` (YYYY-MM), `months` (1–6), `sort` (volume, rising or falling), `location`, `sector` and `source`. Place, sector and source use the same literal substring matching as the vacancy inventory. The response contains inclusive calendar dates for both periods, counts, chart data and rankings. It requires directory access and disables caching. No additional packages or migrations are needed.

The synthetic scale fixture split 100,000 adverts across January and February 2024. The first pass exposed a SQLite boundary issue when midnight timestamps omitted fractional seconds. Binding calendar dates consistently fixed the split of 25,000 and 75,000 and the linked inventory. Browser coverage includes changing the month while a prior request completes. Production verification still requires the directory preflight and a comparison using the same stable application snapshot.

[Temporary Sprint 4 screenshots](https://github.com/Simonwafula/Next_step/actions/runs/50974372228/artifacts/17512237878) show synthetic fixtures at desktop and mobile widths. Chrome checked 320, 390, 768, 1024 and 1440 pixels.

[CI](https://github.com/Simonwafula/Next_step/actions/runs/50974372228) verified 672 passing backend tests (25 warnings), clean dependency checks, Ruff, Node, and management and seeker browser journeys. The [scale check](https://github.com/Simonwafula/Next_step/actions/runs/50974377259) used 100,000 synthetic SQLite postings. Production counts and timings remain unverified.

### Next increment

Sprint 5 (MGT-06) covers geographic reporting for Kenya’s 47 counties.
