# Next Step master task register

Updated 31 December 2026 · [OPS-27 handoff](handoff.md#ops-27--2026-12-27) · Last recorded deployment `a3b4345` · Schema `d0e1f2a3b4c5`

**Start with AUD-01.** The owner needs to decide what may remain public in the analysis downloads. While that decision is pending, review the [profile and alert drafts](#draft-migration-dependencies) before adding migrations. Run the payment and browser checks in staging. Review the urgent [vacancy fix and replay](docs/vacancy-extraction-review.md#replay-on-28-december-2026) before deploying and planning historical repairs. The [vacancy comparison](docs/vacancy-extraction-review.md) separates missing fields from stale data.

**53 open items** · [8 first priorities](#p0-first-priorities) · [35 next](#p1-next-work) · [10 later](#p2-later-work) · [Completed work](#completed-work) · [How to update](#how-to-update)

Use this register for current status and priority. The total includes 11 [feature tasks](docs/feature-todo.md) and two [design decisions](#management-and-design). The [31 December audit](docs/ops-29-review.md) records the management checks, scheduled runs and branch review. Priorities and lead roles are suggestions. No individual assignments or deadlines have been set.

**Ready** means implementation can start. **Draft** means work still needs integration into main. **Partial** means part of the work is integrated. Deployment is recorded separately. **Verify** means evidence is outstanding. **Decision** needs a scope or operator choice. **Later** indicates a proposed improvement. A row stays open until its completion check passes.

## P0 First priorities

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| AUD-01 | Decision | Public analysis downloads | Owner | The document root is fixed. Review `frontend/assets/analysis_outputs/`, including the CSV flagged for contact details. Decide what to withdraw, redact or retain. Record the approved disposition and verify access from an independent client. [Hosting history](AGENTS.md#operational-log) |
| EXTRACT-01 | Verify | Preserve vacancy sections and requirements | Ingestion and frontend | The [two MyJobMag replays](docs/vacancy-extraction-review.md#replay-on-28-december-2026) passed. Review the remaining live layouts. Keep headings and bullets, isolate duties, skills and required vs preferred qualifications, and exclude site text. Preserve original evidence. Test stored fields, API and rendered lists on both layouts, repeated bullets and missing headings. Check all five sources before rollout. |
| TODO-F02 | Draft | Complete direct profile editing | Product engineering | Reconcile `efa5509` with the profile edits in the live checkout and rebase the [migration](#draft-migration-dependencies). Test phone, portfolio, certifications, salary, locations, seniority and URL validation. Verify edits and completeness after reload. [Profile fields](docs/feature-todo.md#todo-f02--complete-profile-editing-fields-and-consistency) |
| TODO-F03 | Partial | Deliver alerts and add notification controls | Product engineering | Saved alerts exist. Review draft `5b926a1`. Protect delivery against a failed commit after email and overlapping runs. Verify one notification and at most one email per match and frequency, read and pause controls, deleted alerts, migration and scheduled run. [Delivery](docs/feature-todo.md#todo-f03--real-job-alert-delivery-and-in-app-notification-center) |
| TODO-F04 | Draft | Preview alert matches | Product engineering | Review `42e4dd6` after TODO-F03. In a browser verify counts, sample jobs, empty state and that preview creates no alert and agrees with delivery. [Preview](docs/feature-todo.md#todo-f04--saved-search-preview-before-creating-an-alert) |
| AUD-09 | Verify | Paystack card and M-Pesa checkout | Payments and QA | In test mode exercise success, cancellation, decline, retry, provider webhook delivery and replay. Verify one settled order produces one 30-day entitlement and one notification. Check account isolation. [Payment checks](docs/payments.md#test-before-going-live) |
| AUD-15 | Verify | Complete browser journey and live vacancies | QA | Repeat the ten guest queries on one dated snapshot. Independently judge the first five results per query, record relevance out of 50 and inspect live destinations separately. Record open, expired and unverifiable links. In staging test login, search, save, tracking, employer redirect, AUD-09 checkout and both sign-out buttons. Reload and confirm the account returns 401. [Guest protocol](docs/guest-search.md#guest-checks-for-aud-15) |
| PLAN-4.1 | Decision | Privacy, consent and deletion | Owner and product | Review public notices, signup and alert consent, retention and deletion scope. Document the approved policy and test withdrawal and account deletion with synthetic records. |

## P1 Next work

[Search and models](#search-data-and-model-quality) · [Extraction and evaluation](#extraction-and-model-evaluation) · [Management and design](#management-and-design) · [Engineering and operations](#engineering-and-operational-checks) · [Seeker features](#seeker-features)

### Search, data and model quality

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| DS-06 | Partial | Independent seniority labels | Data science | Use reviewed or experience-based targets in the notebook. Remove any target-derived inputs. Compare against the keyword baseline on held-out groups and report macro-F1 and per-class results. [Rollout](TODO_NEXTSTEP_SENIORITY_ROLLOUT.md) |
| DS-08 | Partial | Explain the fit score consistently | Frontend | Check the [skills-gap scan](frontend/skills-gap-scan.html) and dashboard. Distinguish weighted fit from skill coverage and hiring probability. Test wording and missing inputs. |
| AUD-37.1 | Partial | Currency-safe salary estimates | Analytics | Weekly medians and part of salary intelligence are scoped. Check market trends and remaining role-family estimates with mixed currencies, one-sided salaries and sparse samples. Confirm each published amount has one currency and a sample count. |
| AUD-37.2 | Partial | Ranking and recommendation records | ML engineering | Link each impression to query, job, position, served features, model version and outcome. Separate views, saves and outbound clicks from confirmed submissions and optional TODO-F08 reports. Audit historical apply labels before retraining. Test missing events and retries. |
| AUD-37.3 | Partial | Recent intelligence exports | Analytics | Apply the documented recent period to exports. Compare boundary dates and exported totals against the report, including empty periods and administrator permissions. [AUD-37 notes](changemap.md#aud-37-update--remaining-fix-4-and-fix-5-items-2026-12-27) |
| PLAN-2.3 | Partial | Personalized search | Search | [The search route](backend/app/api/routes.py) sets response flags. Demonstrate that different signed-in profiles affect ordering when requested and that guest and opt-out results remain stable. |
| T-209 | Draft | Extraction regression checks | Data engineering | Preserve the uncommitted regression CLI and synthetic fixtures on `feat/T-209-extraction-regression-checks`. Separate them from the profile edits. Include the government connector alongside the four publishers. Use ML-EVAL-01 labels to verify per-source precision, recall, F1, coverage, boundaries, evidence and regression exits. |
| T-UX-330 | Partial | More roles in pathways and skills-gap scans | Product and data | Measure coverage, extend the existing market baselines and test supported and sparse roles. Record the coverage change. |
| PLAN-4.2 | Verify | Vacancy freshness across locations | Data operations | Measure distinct active and still-open listings in Nairobi, Mombasa, Kisumu and Nakuru. Test deadline handling and report gaps separately from raw catalogue counts. |
| EMB-02 | Draft | PostgreSQL vector storage | ML and database | Review the [draft migration](#draft-migration-dependencies). Load vectors before building the IVFFlat fallback on an isolated PostgreSQL copy. Check indexed queries, recall, latency, storage and rollback before deciding on production use. [Transition plan](docs/ml-db-production-plan.md) |

### Extraction and model evaluation

[Vacancy evidence and reproduction](docs/vacancy-extraction-review.md) · Start with reviewed examples, then evaluate on held-out adverts. A comparison generated by a second model is a review candidate until a person checks the source.

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| EXTRACT-03 | Partial | Reconcile historical records | Data operations | The [read-only scan](docs/vacancy-extraction-review.md#read-only-historical-triage) found 15 section candidates out of 3,667. Review the other pages before refetching. Review the 813 Nairobi candidates and 18 exceptions. Reconcile stale skill links, protect verified fields, test rollback and repeatability on a copy. Obtain approval before a live backfill. |
| EXTRACT-04 | Verify | Separate role skills from site and employer text | Data engineering | Ingestion extracts from the vacancy sections. The audit can compare excluded full-page matches. Verify additional layouts and stale tags on a copy before EXTRACT-03. Resolve [hybrid extractor evidence and duplicate skill failures](docs/ops-29-review.md#extractor-configuration) before changing mode. |
| EXTRACT-05 | Verify | Detect incomplete vacancies automatically | Data engineering and QA | The read-only `quality-audit` CLI covers missing fields, section boundaries, skill evidence and links. Compare per-source findings with publisher pages, replay and API results on a copy, including government vacancies. Recheck company-only sales evidence in hybrid mode. |
| ADVIS-01 | Decision | Advisory resource reuse | Owner and data | Draft `fd182d0` on `feat/ADVIS-01-advisory-resource-base` includes OCR and reference datasets. Confirm KEMI and KLMIS reuse terms and the scope for publisher data. Review missing sources and data provenance before integration. |
| ML-EVAL-01 | Partial | Human-reviewed reference set | Data and QA | Review the existing 150 pre-labelled adverts, stratify by source, role and county, and add missing cases. Record disagreements, adjudication and evidence. Freeze anonymized development and held-out groups without duplicate leakage. Include synthetic versions of both reviewed pages. |
| ML-EVAL-03 | Ready | Field-specific decision thresholds | Data science | Compare cutoffs on validation data against current settings, including 0.68 for top skills. Specify costs for false positives, misses, missing scores and abstentions. Version the chosen policy and evaluate once on held-out data. |
| ML-EVAL-04 | Ready | Confidence calibration | Data science | Compare score bands with observed correctness and sample sizes by field and source. Assess reliability and calibration error on held-out labels. Mark heuristic scores explicitly and keep fit scores separate from hiring probabilities. |
| ML-EVAL-09 | Partial | Reproducible model versions | ML engineering | Record parser, skill mapping, threshold, feature, model and dataset versions alongside evaluation and serving records. Replay a frozen case and reproduce ordering, labels and evidence. |
| ML-EVAL-12 | Partial | Monitor quality drift | Data operations | `quality-drift` compares saved audits per source, applies a sample minimum, reports unavailable metrics and clears alerts on recovery. Establish ambiguous-skill and ranking baselines and verify scheduled alerting. [Runbook](docs/runbook.md) |
| ML-EVAL-13 | Ready | Validate labour market indicators | Analytics | Compare skill demand and location counts against reviewed adverts. Measure source and county coverage, duplicates and uncertainty. Check currency and sparse groups with AUD-37.1 before publishing trends. |
| ML-EVAL-14 | Partial | Release and rollback checks | ML engineering | Extend ranking gates to cover extraction quality, held-out ranking, latency and fallback. Record acceptance limits before evaluation. Reject a degraded candidate, restore the previous version and verify results on staging. |

Five evaluation proposals extend current rows. ML-EVAL-02 uses T-209, ML-EVAL-05 uses DS-06, ML-EVAL-06 uses AUD-15, ML-EVAL-07 uses DS-08 and ML-EVAL-08 uses AUD-37.2. Count each once. The online checks are in [P2](#p2-later-work).

### Management and design

The [management checks](docs/ops-29-review.md#management-directories) are complete. The two design choices below still need owner review.

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| PLAN-25 | Decision | Staff and seeker navigation | Owner and design | Review the [navigation plan](docs/plans/2026-12-22-management-and-seeker-navigation.md). Record which roles may see and change each area and agree on the first implementation. |
| DES-26 | Decision | Workspace walkthrough | Owner and design | Review the [prototype](docs/design/README.md#decisions-for-review) with PLAN-25. Decide the landing view, mobile evidence placement and single-vacancy versus shared-company edits. The prototype simulates writes. |

### Engineering and operational checks

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| H-04 | Partial | UTC handling | Backend | Inventory remaining naive timestamps. Normalize boundaries consistently and test expiry, week changes and stored timestamps across time zones. |
| H-05 | Partial | Login throttling | Backend | Trusted proxy handling and IP limits exist. Add account-aware backoff and test retry timing, recovery and independent users behind a shared IP. |
| M-06 | Partial | Performance and memory | Backend | Profile search, recommendation, role directory and export workloads. The second role page exceeded 12 seconds during the [snapshot check](docs/ops-29-review.md#management-directories). Bound expensive queries and repeated model loads. Compare p95 latency and peak memory under concurrent requests. |
| M-08 | Draft | Reproducible builds | Platform | Review `f397425` on `feat/M-08-deps-build`. Pin the base image digest, build the image and verify non-root startup, the CPU wheel, CLI and migrations without reload. Runtime verification under AUD-21 passed. |
| M-09 | Partial | Statistical and concurrency tests | QA and data | Compare current coverage to the audit. Add missing cases for sparse and non-finite inputs, model fallback, evaluation splits and competing writes. Run affected checks on SQLite and PostgreSQL. |
| GOV-01.1 | Decision | Government feed scheduling | Data operations | Investigate the 31 December service timeout. Compare the government-only draft with the [dedicated ingestion timer](deploy/systemd/nextstep-ingestion.service). Confirm each source runs once per interval. Retire redundant scheduling or test the chosen schedule and update the runbook. |
| PLAN-1.2 | Verify | Administrator and manager access | Operations | Recheck configured roles with designated accounts. Confirm the intended views and denials. Record results without account identifiers. [Access rules](docs/management.md) |
| AUD-15.1 | Verify | Password reset delivery | Operations and QA | Verify actual SMTP delivery to a test mailbox, the intended reset destination, single use and old-session revocation. Link the outcome to AUD-15. |

### Seeker features

The [feature specifications](docs/feature-todo.md) contain the detailed acceptance cases. Use synthetic accounts and isolated data for writes.

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| TODO-F05 | Draft | Tracker follow-ups and calendar export | Product engineering | Review `c3d7720` after TODO-F04. Protect reminders against retry after a failed commit. Verify a scheduled run, persisted interview details after reload and a browser calendar download without calendar account access. |
| TODO-F06 | Ready | Interview preparation | Product engineering | Use the applicant’s own application and selected profile fields. Ground negotiation tips in salary evidence. Test access, provider fallback and private notes. Verify the configured provider with a synthetic prompt. |
| TODO-F07 | Ready | Role insights page | Product engineering | Connect the existing insights API. Test populated roles, small samples and missing data with clear explanations. |
| TODO-F08 | Ready | Outcome feedback | Product engineering | Save optional outcomes and rejection notes once per submission. Verify owner-only access and follow-up behavior. |

## P2 Later work

| ID | State | Work | Lead | Next action and completion check |
| --- | --- | --- | --- | --- |
| ML-EVAL-10 | Later | Shadow ranking | ML engineering | After PLAN-4.1 and ML-EVAL-09, compare current and candidate rankings on the same eligible inputs without changing displayed results. Measure top-five disagreement, errors, p95 latency and resource cost. Test shutdown and minimize retained data. |
| ML-EVAL-11 | Later | Controlled search experiments | Product and data | Validate stable user assignment and event parity with identical A/A groups. For A/B, predefine eligible users, seven-day search save rate, minimum lift, sample size, duration and stopping rules. Check latency, empty results and dead links. Report uncertainty and defer conclusions if underpowered. |
| TODO-F09 | Later | Seeker assessments and badges | Product | Define eligibility, retakes and sharing consent. Verify score provenance and candidate control of visibility. |
| TODO-F10 | Decision | Employer portal | Owner and product | Resolve T-UX-340 by agreeing on a narrow employer scope. If adopted, test provisioning, owned postings and applicant access across two employers. |
| TODO-F11 | Later | Source health and review queues | Data operations | Check the [Runinga DNS retries](docs/ops-29-review.md#scheduled-pipeline) with zero reported failures. Define failure thresholds and show source health and low-confidence records. Test alerts, evidence and reviewer permissions against degraded fixtures. |
| TODO-F12 | Later | County and commute insights | Product and data | Validate location coverage and salary sample sizes. Show sparse-data states and avoid unsupported commute estimates. |
| T-1A12 | Partial | Seniority rollout | Data science | Actions 0–2 are recorded. Continue with feature extraction in [action 3](TODO_NEXTSTEP_SENIORITY_ROLLOUT.md#action-3-add-stronger-extracted-features) and DS-06. Keep predictions internal until the [rollout criteria](docs/seniority_rollout_policy.md) are met. |
| T-800 | Partial | Grounded career content | AI engineering | Replace T-801 placeholders, retrieve verified sources (T-802), cite them (T-803), check safety and factual accuracy (T-804) and evaluate relevance and faithfulness (T-805). Keep unsupported generators out of public claims. |
| PLAN-5.4 | Later | Role and county landing pages | Product and frontend | Validate demand and catalogue depth. Test stable URLs, relevant jobs, sparse pages and search indexing. |
| T-UI-090 | Partial | Obsolete assets and feature claims | Frontend | Check external callers before removing the SVG logo or legacy scripts. Resolve the [public claims](docs/ops-29-review.md#public-copy) about alert delivery, CV building, interview preparation, trial pricing and rewards. |

## Draft migration dependencies

Production is at `d0e1f2a3b4c5`. The following local changes are outside that release.

| Task | Local commit | Migration | Parent and dependency |
| --- | --- | --- | --- |
| TODO-F02 | `efa5509` | `e7f8a9b0c1d2` | Old parent `d5e6f7a8b9c0`. Rebase profile certifications before integration. |
| TODO-F03 | `5b926a1` | `e1f2a3b4c5d6` | Parent `d0e1f2a3b4c5`. Alert delivery must precede preview and reminders. |
| EMB-02 | `2a526f5` | `e6f7a8b9c0d1` | Parent `d0e1f2a3b4c5` on `feat/EMB-02-vector-storage`. A separate pgvector worktree has uncommitted changes. |

Choose an order before combining the migrations. TODO-F03 and EMB-02 currently create two heads together. Verify a single head, a fresh install, an upgrade from the deployed schema and rollback on an isolated copy. See the [deployment guide](docs/deployment.md).

## Completed work

These are the milestones reconciled in this review. The [change log](changemap.md) retains the full history.

| IDs | Verified outcome | Evidence and remaining boundary |
| --- | --- | --- |
| MGT-00 through MGT-05 | Overview, companies, vacancies, roles, skills, education and market indicators reconciled against independent counts. | [Snapshot and limits](docs/ops-29-review.md#management-directories). Staff authorization stays under PLAN-1.2. |
| OPS-27.1 | Compared the first scheduled run after restart and the next nonempty run with the previous run. | [Pipeline evidence](docs/ops-29-review.md#scheduled-pipeline). No historical repair approved. |
| EXTRACT-02 | Verified both saved vacancy layouts, metadata, employer-labelled application routes, rejected links and listing fallback. | [Replay](docs/ops-29-review.md#vacancy-links). Additional layouts stay in EXTRACT-01 and live employer checks in AUD-15. |
| OPS-27, M-07, M-10, AUD-37 core | Four production migrations, session revocation and rotation, single-use resets, salary events, input limits, ranking and deduplication shipped. | [Release record](handoff.md#ops-27--2026-12-27). Follow up on the three AUD-37 rows above. No further migration is pending for this release. Historical backfill remains a separate decision. |
| FEAT-01, TODO-F01 | Feature review and reviewed CV import shipped. | [CV checks](backend/tests/test_cv_import.py). PDF, DOCX and TXT are supported. Scanned PDF recognition remains out of scope. |
| AUD-21, DS-01, EMB-01 | Runtime dependencies, semantic search and canonical embeddings were verified. | [Deployment](docs/deployment.md) and [OPS-24](handoff.md#ops-24--2026-12-22). EMB-02 is separate. |
| GUEST-01, GUEST-02, GUEST-03, GUEST-04 | Controlled benchmark, ranking, evidence, dates and application links are complete. | [Benchmark](docs/guest-search.md). Live availability belongs to AUD-15. |
| DS-07, DS-09, DS-10, DS-11, DS-12 | Grouped splits, evaluation changes, click-based negatives, dbt grain checks and label/report implementation were integrated. | [Implementation log](changemap.md). The target used by the notebook still needs DS-06. |
| AUD-08, PAY-02, PAY-03, PAY-04 | Paystack-only integration, settlement checks and deployment completed. | [Payments](docs/payments.md). Provider-originated delivery and checkout evidence remain under AUD-09. |
| AUD-10, AUD-12, AUD-13, AUD-14 | Sign-out, Google callback, public health and homepage fixes shipped. | [Audit history](AGENTS.md#operational-log). Repeat browser checks under AUD-15. |
| OPS-25, PIPE-04, PIPE-06, GOV-01 | Scheduled pipeline, operational reporting, source-quality changes and timer coverage shipped. | [Ingestion workflows](docs/ingestion-workflows.md). |

## Scope and history

- This register supersedes the numbered readiness plan at `6cbbfb0`. `PLAN-2.3`, for example, retains its former section number. Other dotted IDs identify outstanding parts of a parent task. Each row counts once, even when it covers several related legacy IDs.
- T-000e is an old scan milestone. T-1A0, T-200, T-300, T-303 and T-403 are historical group headings. Track outstanding work in the specific model, extraction, search and management rows. T-UI-110 is covered by the seeker features. T-UX-340 is the scope decision for TODO-F10.
- T-UI-100 and the broader institutional portal remain deferred. [Deferred ideas](docs/feature-todo.md#evaluated-and-not-adopted-for-now) include LinkedIn sync, calendar OAuth, WhatsApp-first alerts, partner keys and standalone generators. Beta communications and automatic rewards remain uncommitted product ideas.
- [ChangeMap](changemap.md) and [handoffs](handoff.md) are dated evidence. Earlier push failures, provider choices and deployment notes describe their own sessions. Use the latest verified release for current state.

## How to update

1. Find the ID here before opening a branch. Update its row and the priority totals when work changes. For a new task, give it one ID, a proposed priority, a lead role and a check that demonstrates completion.
2. Keep detailed procedures in the linked specifications. For tasks with a [Pilot record](.pilot/tasks/), update its execution status and remaining steps alongside this register. A task awaiting review or verification stays in progress.
3. Follow the [repository completion checks](AGENTS.md#definition-of-done-for-every-task) and run `node --check` for changed frontend scripts. Record results, commit and release evidence in the change and handoff logs. Move a finished row to Completed work after its acceptance checks and remote verification pass. Distinguish a merge from deployment and live verification.
