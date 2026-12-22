# NextStep workspace and navigation plan

**PLAN-25 · Draft for review · 22 December 2026**

The first design review should answer one question. Can an administrator explain a surprising number, correct a record and get back to the same report without starting over?

This proposal covers staff and job seeker journeys. No permissions, routes, schedules or production records change in this planning task.

## What to build on

[Management](../management.md) already has company, vacancy, role, requirement and labour market directories, metric definitions and some links that preserve filters. [Admin](../../frontend/admin.html) holds source monitoring, runs, duplicate review, moderation, education mappings, user and billing controls and logs. [The seeker dashboard](../../frontend/dashboard.html) has market fit, feed, application, plan and profile tabs.

Use a common staff navigation structure over the existing pages. Retain old URLs and access checks. Keep the seeker experience separate, with the same navigation conventions. Preserve MGT-06 for reporting across Kenya’s 47 counties. The sequencing below is a proposal to address navigation and data quality before expanding geographic reporting. Existing MGT-00 through MGT-05 verification work stays open.

### What the catalogue tells us

One read-only, repeatable-read snapshot of the application database on 22 December at 08:27 UTC used the [management counting rules](../../backend/app/services/management_metrics.py). Counts change as data arrives.

| Observation | Design implication |
| --- | --- |
| 2,952 active vacancies, 206 inactive, 0 confirmed merged rows | Reconcile all 3,158 indexed rows. Distinguish active in NextStep from confirmed open at the employer. |
| Every active vacancy has a standardized title, with 2,113 distinct standardized titles | Measure accuracy separately from completeness. Inspect variants and a labelled sample before grouping similar roles. |
| 149 active vacancies lack a named company | Start with an actionable queue whose count and records staff can verify. |
| 1,754 lack a city or region | Keep unknown locations visible in geographic reports. Separate remote work and multi-location adverts. |
| Only 2 have a positive stored salary bound | Withhold unsupported salary comparisons. Show the sample size and separate estimates from advertised pay. |
| 600 possible duplicates across the catalogue | Show pending pairs separately. Confirmed merges alone change retained counts. |
| Five distinct posting source labels among active records | Count websites, configured feeds, runs and posting labels separately. A label may represent many sites. |

## First walkthrough to review

Use synthetic listings for the walkthrough. The numbers below are illustrative.

1. **Overview.** Choose “12 vacancies missing a company”. Show the measurement date, denominator and rule. Open exactly those 12 records.
2. **Filtered vacancies.** Choose one source, sort by newest and open a vacancy. Keep the filter summary and a clear “Back to filtered vacancies” action.
3. **Vacancy detail.** Show the advertised title, source excerpt, employer evidence and original listing beside the current company, occupation, family and location. Distinguish extracted, inferred, missing and staff-confirmed fields. Show unavailable evidence honestly.
4. **Correction preview.** Search existing companies and aliases before offering “Add company”. Explain the difference between linking one posting and renaming the entire company. Require a reason. Show the changed fields, affected records and expected count change.
5. **Return.** After a successful single-record link, the missing-company count becomes 11 on a fixed fixture. Display a receipt with history and undo. If the row leaves the filter, focus the next row and explain why. Return to the original report with its period intact.
6. **Repeat for an occupation.** Compare “Accountant II – Nairobi” with its cleaned title, occupation and family. Preserve seniority and location evidence. Review one vacancy before considering any broader rule.

**Failure cases to demonstrate** include a stale edit from another administrator, a network retry, a missing source page, an expired session, no supporting evidence and a viewer opening a restricted link. Do not display a successful change until the server confirms it.

### Proposed screen layout for discussion

```text
Overview  /  Data quality  /  Missing company  /  Vacancy 184
Back to 12 results                                  All vacancies

Accountant II – Nairobi                         Active in catalogue
Original advert and evidence       | Current record
Source and observation dates       | Company       Missing    Link
Original title and excerpt         | Occupation    Accountant Review
View listing                       | Location      Nairobi
                                   | Change history

Previous vacancy                3 of 12                Next vacancy
```

On a phone, show the back link and title first. Put the field under review beside its evidence in the reading order, followed by the proposed change, impact and action. Keep the previous and next controls reachable without scrolling through the entire advert.

## Navigation and information design

| Staff section | What the user should be able to do |
| --- | --- |
| Overview and review inbox | See what changed, what needs attention, who owns it and which items are overdue. |
| Catalogue | Move between companies, vacancies, occupations, skills, education and places. Distinguish organizations from registered employer accounts. |
| Sources and runs | Follow a site to a run, its imported records, rejected items and errors. Trace a vacancy back to its source when evidence exists. |
| Labour market | Compare complete periods and explore demand by role, employer, industry, skill and geography. Open supporting vacancies. |
| Platform | Inspect data quality, pipeline health, model coverage, drift and last successful runs. Keep operational actions permissioned. |
| Administration | Keep accounts, access, billing and change history separate from catalogue editing. |

**Back** returns to the previous screen with the exact search, filters, sorting, page, scroll position and keyboard focus. **Up** goes to the parent collection. A vacancy reached from a company can offer both “Back to company” and “All vacancies”. On direct entry, use a clear parent link. Make browser Back, Forward, refresh and copied links work. Keep sensitive information out of shareable URLs.

Use one persistent desktop navigation and a compact mobile menu. Support keyboard navigation, labelled controls, readable tables, visible focus, and loading, empty and error states. Place cross-directory search and saved views after the main drill-down paths work. Search must respect the same permissions as each directory.

Each important metric needs a plain-language question, value, unit, population, period, comparison, latest observation, coverage and evidence link. Keep the unit of analysis consistent. A count of companies opens companies, then vacancies. Flag a change in source coverage before interpreting a rise as growing demand. Explain any difference in live totals after navigation.

## How edits should work

| Object | First permitted action proposed | Higher-impact work to design separately |
| --- | --- | --- |
| Company | Add, link or correct a name or sector with a preview of linked postings | Merge aliases, transfer links, verify or archive. Never change account ownership through a company edit. |
| Vacancy | Correct a company, occupation or location link with evidence | Change status in bulk, merge duplicates or introduce manual postings with explicit provenance. |
| Occupation | Add a canonical title and family, then remap one vacancy | Apply a versioned rule to a selected historical set, future imports or both. Preview examples and exceptions. |
| Source | Inspect status and draft a source with a supported connector | Test in isolation, review results, approve, enable, pause and roll back a configuration version. |
| Skills, education and place | Inspect aliases, unmapped values and linked vacancies | Add or change mappings with a preview of affected records and dependent reports. |

### Safeguards before the first write

- Keep current server permissions. Verified administrators alone may publish corrections initially. Managers, analysts and data quality staff retain directory reads. Finance and viewer accounts retain overview access. Ordinary users cannot access staff data. A later proposal can let data quality staff submit drafts. No catalogue action grants access to candidate, billing or credential records.
- Preserve the source record, computed suggestion and approved value separately. The [processor](../../backend/app/services/post_ingestion_processing_service.py) can reassign a title during processing. An approved field correction should survive a rerun. When new evidence conflicts, request review. Reverting a correction should reveal the current computed value and preserve history.
- Save the validated change and its audit event together. Record actor, time, reason, old and new values, affected IDs, scope and version. Reject stale writes, handle repeated submissions once, require a new preview when affected records change, and log reversals. A failed write leaves both data and totals unchanged.
- Show which reports, search results or models need refreshing. Label pending refreshes and reconcile counts after completion. Keep historical reports reproducible. Do not train models automatically on unreviewed corrections.
- Reconcile the [connector configurations](../../backend/app/ingestion/runner.py), [HTML scrapers](../../backend/app/scrapers/config.yaml), run history and posting labels using stable source IDs. Mark ambiguous links unknown. Choose one authority for published configuration before introducing writes. Use approved connectors and destination checks. Keep credentials, raw configuration and executable code out of the editor.

## Delivery sequence and acceptance

| Order | Planning item | Evidence needed to move on |
| --- | --- | --- |
| 1 | NAV-01 · Shared navigation and read-only walkthrough | Desktop and mobile users can complete both walkthroughs up to preview. Back and Up work from a filtered list, a cross-link and a direct URL. Totals reconcile on a fixed snapshot. |
| 2 | EDIT-01 · Company linking and creation | A verified admin can create or select one company, link a vacancy, reload, reprocess and undo. Two browsers prove conflict handling. Other roles cannot write through the API. |
| 3 | MAP-01 · Occupation review | Review raw, cleaned and mapped values side by side. A one-record correction survives reprocessing, leaves similar vacancies alone and has an audit trail. |
| 4 | SRC-01 · Source directory and run history | Test successful, failed, skipped, stale and never-run sources. Differentiate zero results from failed collection. Reports trace to actual adverts or clearly report missing attribution. |
| 5 | GOV-EDIT-01 · Controlled changes at scale | Test source drafts, approvals, duplicate resolution and bulk mapping on staging. Preview affected counts, handle concurrent changes and demonstrate rollback. |
| 6 | MGT-06 and reporting | Reconcile county totals and unknown locations, explain overlap, show evidence and suppress unreliable comparisons. Add saved views and permitted exports after access review. |
| Parallel design | SEEK-NAV-01 · Seeker journey | Follow a recommendation to its evidence, employer, related roles and skill gaps, save or track it, then return to the same feed. Verify keyboard and mobile use and account isolation. |

For seekers, start with **My next actions**, **Find jobs**, **Applications**, **Skills and career paths**, **Market insights** and **Profile**. Test whether users can explain a match and choose a next action without staff terminology. Keep private progress and account data scoped to the signed-in user.

## Decisions for the design review

1. Which daily decision matters most on the landing page? The proposed default is an inbox of exceptions alongside the overview.
2. Who should be able to propose, publish and reverse changes? Start with admin-only writes until delegation is agreed.
3. Which correction should the first preview cover? Start with a single vacancy and keep bulk or future rules opt-in.
4. Which source changes need a second reviewer? Start with a draft and a separate publication step for anything that changes live collection.

The next deliverable is a desktop and mobile walkthrough with sample records, including the failed-save and return paths. Review it before implementing changes. Capture task completion, time to find supporting evidence, lost-filter incidents and whether the operator can predict a correction’s scope. Compare against the current pages before setting improvement targets.
