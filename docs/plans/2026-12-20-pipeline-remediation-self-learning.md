# Pipeline Remediation & Self-Updating Models Plan

Created: 2026-12-20
Status: PENDING
Approved: No
Iterations: 0
Worktree: Yes

> **Status Lifecycle:** PENDING → COMPLETE → VERIFIED
> **Approval Gate:** Implementation cannot proceed until `Approved: Yes`.
> **Worktree:** Use a git worktree per phase/branch and follow `AGENTS.md` (tests, changemap, handoff, push).

## Summary

**Goal:** Bring the NextStep production data pipeline to a reliable, observable, and self-updating state: complete and scheduled ingestion, correct deduplication, full semantic-embedding coverage with pgvector retrieval, higher-quality extraction, a working analytics/model layer, and a governed continuous-learning loop for embeddings, ranking, and taxonomy proposals.

**Non-goals for the first pass:** Auto-merging taxonomy changes without review, LLM-authored labels without evidence, payments/frontend work, and a full migration of all historical SQLite data beyond what is needed to measure and backfill the active corpus.

## Baseline snapshot (read-only inspection, 2026-12-20)

| Area | Current state |
|---|---|
| Jobs | 2,988 rows, all processed |
| Canonical embeddings | 611 `e5-small-v2` (20.4%) |
| Incompatible embeddings | 100 `intfloat/e5-small-v2` (ignored by search) |
| Jobs without any embedding | 2,277 |
| Embedding storage | `job_embeddings.vector_json json`, 384 dims, no vector index, no unique key on `(job_id, model_name)` |
| Dedupe | 2,988 map rows, 575 duplicate links all `pending`; incremental `OFFSET` pagination bug skips jobs when backlog > batch size (reproduced: 1,000 jobs → 600 processed with batch 200) |
| Live schedule | Only `nextstep-pipeline.timer` every 6h: `--scrape --no-ingest --process --dedupe --no-embed --analytics` |
| Unused schedules | Embeddings, drift, ranking training, Celery/beat, dbt are not installed/running |
| Ingestion | Connectors disabled in live pipeline; `gov_careers` 1,304 jobs last refreshed 2026-12-12, only 244 with skills |
| Extraction | Patterns mode; 1,720 / 2,988 jobs with skill links; `facebook.com` 0/106, baseline 0/100 |
| Ranking | No model artifact; 73 serving-log rows, 0 application/outcome events |
| Analytics | `skill_trends_monthly` 1,331 rows; `role_evolution` 9 rows; `metrics_daily` 0; role baselines 0 |
| Migrations/runtime | `alembic_version` has two rows; `alembic` and `dbt` absent from runtime venv; live scraper edits uncommitted |

## Design principles

1. **Deterministic first, learned second.** Rules and normalization own extraction; learned/LLM components propose or rank behind evaluation gates.
2. **No silent degradation.** Missing embeddings, failed sources, stale models, and skipped stages must be visible in `ProcessingLog`, health/admin APIs, and alerts.
3. **Version everything that changes behavior.** Embedding model, embedding input template, feature contract, ranker version, taxonomy version, cleaning version, and prompt/provider version.
4. **Evaluate before promotion.** Candidate models are trained, scored offline against the active model on a time-based holdout, then shadowed before promotion.
5. **Safe autonomy.** Routine refresh is automatic; destructive or semantic changes (taxonomy edits, active model switch) require thresholds and either automatic rollback or admin approval.
6. **Idempotent and lock-protected.** Every scheduled job is safe to retry and cannot overlap itself.
7. **Privacy and auditability.** Training data excludes direct PII; model lineage records dataset window and feature version; every promotion/rollback is audited.

## Task plan

Task IDs are proposed; create one feature branch per task or small task group.

### Phase 0 — Pipeline correctness and operability (P0)

| ID | Task | Changes | Acceptance |
|---|---|---|---|
| PIPE-01 | Pipeline locking and idempotency | Add `flock` lock in the CLI/systemd pipeline entry (same pattern as embeddings service); add unique constraint/index `job_embeddings(job_id, model_name)` and supporting index; add `processing_log` run IDs/status per stage | Two concurrent pipeline invocations: second exits cleanly as `skipped_lock_held`; no duplicate embedding rows; migration round-trip tested on SQLite and Postgres |
| PIPE-02 | Fix incremental dedupe pagination and scalability | Replace shrinking-set `OFFSET` loop in `app/normalization/dedupe.py` with keyset pagination on `job_id` (`WHERE job_id > :last_id`) or snapshot IDs before batching; avoid rebuilding full LSH from all history each run (persist MinHash signatures or batch baseline with a cap); add duplicate resolution policy for pending rows | 1,000 new jobs with batch 200 → 1,000 processed; rerun processes 0; test covers >1 batch; duplicate spike/backlog run measured under 5 min at current corpus |
| PIPE-03 | Correct stage/source failure semantics | `run_incremental_sources()` and scrapers must report per-source failures (error, counts, duration, pages, HTTP status); pipeline step status is `error`/`degraded` when all or some sources fail according to policy; add per-job savepoints or failure counters in `process_job_posts` so one bad row does not roll back the batch; define whether later stages may run after a failed stage | Mocked connector failure appears in `ProcessingLog` and fails strict pipeline; partial scraper failure (e.g. 429) is recorded as `degraded` and visible; one malformed job does not discard 1,999 good rows |
| PIPE-04 | Complete scheduling and stage coverage | Decide and document enabled stages; wire `nextstep-embeddings` (30 min), ingestion connectors, drift, analytics, and ranking jobs with separate timers/locks and non-overlapping cadence; commit installer/systemd drop-ins so live units match `deploy/systemd/` | Systemd timer list shows each intended job; ingestion starts after `ingest_state.last_run_at < interval`; embedding coverage logged each run; no two jobs run overlapping writes |
| PIPE-05 | Migration and runtime hygiene | Resolve dual Alembic heads and add additive migration(s) for embedding index/constraint/components; remove production reliance on startup `create_all` for schema evolution; reconcile runtime/requirements drift (including `alembic` availability) with owner approval; commit live scraper edits after review | `alembic current` shows one head; fresh migration upgrade/downgrade tests pass; runtime check can import/run migration command; no unexplained runtime dependency drift |
| PIPE-06 | Observability and audit fields | Add per-stage counts in/out, durations, failures, duplicate counts, confidence distributions, embedding model/dim/degraded state, and model versions to `ProcessingLog`; add basic admin/health status for coverage and last successful runs | `ProcessingLog` payload includes the audit fields; `/api/health` or admin status reports last pipeline/embedding/model state without leaking secrets |

### Phase 1 — Embeddings and retrieval (P0/P1)

| ID | Task | Changes | Acceptance |
|---|---|---|---|
| EMB-01 | Canonical embedding identity and backfill | Choose one active model id (default `e5-small-v2` v1); migrate/drop the stray `intfloat/e5-small-v2` rows by re-embedding under the canonical id; add a model metadata table/registry entry; backfill all active jobs with titles + descriptions | `job_embeddings` has one active model version; canonical coverage ≥95% of jobs with usable text; search never sees mixed model names without explicit metadata |
| EMB-02 | pgvector storage and index | Add `vector(384)` column + HNSW (or IVFFlat fallback) index and `(job_id, model_name)` unique index; migrate JSON vectors in batches; keep backward-compatible read path during rollout; update ORM and search queries | p95 vector retrieval benchmark recorded at current and 10x volume; exact/near-duplicate count 0; migration idempotent and reversible; SQLite tests still pass |
| EMB-03 | Embedding input and degraded-mode correctness | Embed title + cleaned description with e5 `passage:` prefix and query with `query:` prefix; define truncation strategy (prioritize title, cap description tokens); skip/handle jobs without text explicitly; never persist hash-fallback vectors under the canonical model name; record content hash/model version so changed jobs re-embed | Unit tests verify prefix, input composition, truncation, hash fallback isolation, and re-embed on content change; coverage report distinguishes no-text jobs |
| EMB-04 | Hybrid semantic retrieval | Move vector retrieval before pagination: candidate retrieval via pgvector ANN + keyword/trigram search, then fusion/rerank; compute features for a bounded candidate set; ensure unembedded jobs are not unfairly bottom-ranked (use coverage-aware scoring); retain SQLite fallback | Query with pure semantic match returns relevant non-keyword job; page 2 does not ignore semantic score; latency budget documented; test covers empty/degraded fallback |
| EMB-05 | Embedding refresh SLA | Schedule incremental embeddings after each pipeline/scrape plus periodic gap scan; alert if active-job coverage <95%, newest job without embedding >1h, or model inactive | Synthetic new job gets embedded within one schedule cycle in staging; coverage dashboard/health reflects it |

### Phase 2 — Extraction, normalization, and data quality (P1)

| ID | Task | Changes | Acceptance |
|---|---|---|---|
| EXT-01 | Land safe text/URL fixes | Review and fix the unmerged AUD-26..31 branch blockers: case-sensitive label segmentation, no false location splits, `extract_application_url` whole-page fallback restricted to explicit apply links; add prose regression corpus | Golden regression tests pass for `capacity building`, `relocation`, `Real Estate`, and sidebar apply-link cases; branch merged only after review |
| EXT-02 | Description cleaning and extraction version | Implement real `description_clean` (HTML unescape, boilerplate/nav removal, whitespace/encoding normalization) with a cleaning version; re-extract affected jobs in batches; store evidence/confidence/version on `JobEntities` | Reprocessing same input is deterministic; clean descriptions differ from raw appropriately; extraction version recorded; backfill dry run count reviewed before apply |
| EXT-03 | Coverage-driven extraction fixes | Diagnose low coverage for `gov_careers` (19% skills), `facebook.com` (0), baseline; add source-aware detail extraction and failure reporting where needed; re-run dry-run org/location backfills after rule fixes | Per-source coverage report improves and is included in admin/health; no regression in golden set; backfills applied only with approval |
| EXT-04 | SkillNER hybrid shadow evaluation | Run SkillNER in shadow on a labeled sample, compare precision/recall/evidence against patterns; set confidence thresholds and denylist; promote to hybrid mode only if metrics improve | Shadow report saved; golden set threshold; `SKILL_EXTRACTOR_MODE` switch documented and reversible |
| EXT-05 | Data-quality gates | Add pipeline gates for missing description rate, generic titles, empty skills, confidence median, and source drift; reject/degrade flagged batches rather than silently processing | Pipeline log reports gate outcomes; deliberately malformed source fixture triggers alert/degraded status |

### Phase 3 — Analytics and ranking model correctness (P1/P2)

| ID | Task | Changes | Acceptance |
|---|---|---|---|
| AN-01 | Working analytics layer | Replace/expand toy dbt views with documented models (sources, staging, skill trends, role evolution, role baselines, metrics_daily), dbt tests, and a scheduled run; or explicitly choose SQL-only analytics and remove dbt from docs. Backfill `metrics_daily` and role baselines from existing data | `dbt build`/analytics run succeeds; models have tests; `metrics_daily` and role baselines > 0; freshness and row counts exposed |
| AN-02 | Drift monitoring | Schedule drift checks; persist drift metrics and alert thresholds for skills/titles/salary; feed admin status | Drift run produces recorded scores; stale/failed run alerts; baseline snapshot stored |
| RNK-01 | Shared train/serve feature builder | Extract one feature builder used by search and trainer; include description/skills/user context consistently; version feature contract; add parity test between trainer and serving feature outputs | Parity test passes for same job/query/context; feature version in logs/registry; no missing-key features |
| RNK-02 | Interaction and outcome logging | Extend serving log with model/version/rank/position/candidate context (privacy-safe), deterministic event ids, click/apply/outcome linkage, deduplication, retention policy; add outcome ingestion from applications/ratings | Synthetic click/apply/hire events appear once, linked to serving event and model version; PII scan clean; admin can inspect counts |
| RNK-03 | Training dataset builder and evaluation | Time-based train/validation split; label maturity window; negatives from same-session impressions; minimum-sample gates; offline metrics (`NDCG@10`, `MRR`, precision@k, calibration) against heuristic and active model; persist reproducible dataset summary | Training on fixture data produces deterministic metrics; insufficient data returns skipped with reason; no model trained on < threshold positives |

### Phase 4 — Self-updating / learning pipeline (P1)

**Goal:** new jobs are embedded automatically; ranking retrains, evaluates, shadows, and promotes itself under guardrails; taxonomy/normalization learns from new data through evidence and review rather than unreviewed mutation.

| ID | Task | Changes | Acceptance |
|---|---|---|---|
| SL-01 | Model registry v2 and artifact safety | Move model metadata from ad-hoc file to versioned registry (DB table `model_versions` or atomic JSON with checksums) tracking stage (`candidate`, `shadow`, `active`, `retired`), metrics, dataset window, feature contract, artifact path outside web root, rollback pointer; add admin CLI/API `model status/promote/rollback/history` | Promote/rollback creates audit rows; active pointer is atomic; old artifact retained for rollback; registry path not publicly served |
| SL-02 | Automatic embedding lifecycle | Every pipeline run enqueues changed/new jobs; content hash detects edits; model change triggers background re-embed under a new model version into a separate table/namespace; dual-read shadow evaluation; activate only when coverage and sampled retrieval quality pass | New job embedded within SLA; changed job re-embedded; model upgrade can be rolled back without corrupting active vectors; mixed-version vectors are impossible |
| SL-03 | Automatic ranker retrain → shadow → promote loop | Scheduled data builder checks gates (e.g. ≥200 positives, ≥5 negatives per positive, sufficient feature/version diversity); trains candidate logistic/GBDT ranker; offline gate vs active model (no metric regression beyond tolerance, slice checks); shadow scoring for a fixed window; promotion rules with exploration slice and latency guardrail; automatic rollback on degradation; skip reason logged when gates fail | Fixture-backed test runs train→shadow→promote and train→reject; active model metrics never regress in test; degraded candidate is disabled automatically; serving logs active model version |
| SL-04 | Taxonomy and extraction continuous improvement | Nightly mine unresolved skill/title/company/location tokens and low-confidence matches; cluster/propose aliases/mappings with evidence; auto-apply only exact, high-confidence, frequency-qualified proposals that pass a frozen golden set (and are easy to reverse); queue ambiguous proposals for admin review; no automatic LLM-only labeling | Golden set precision stays above threshold; auto-applied proposals are reversible and audited; admin queue shows pending proposals with evidence; LLM suggestions never auto-promote |
| SL-05 | Feedback loop and bias controls | Add exploration slice (e.g. 5–10% randomized/diversified impressions), position-bias correction or position normalization, bot/duplicate filtering, and outcome weighting; cap influence of any single source or employer; protect against self-reinforcing rankings | Simulation/fixture test shows exploration jobs receive exposure; position-normalized training dataset summary; bot events filtered; slice metrics reported by source/location |
| SL-06 | Monitoring, drift, and auto-rollback | Metrics for embeddings coverage/freshness, ranker NDCG/CTR/apply-rate, feature drift (PSI/KS), slice performance, pipeline failures, and model staleness; alerts to admin; automatic fallback to previous active model if serving error rate, latency, or guardrail metric breaches threshold | Staging alert fires on induced drift/error; rollback occurs automatically for failed canary; dashboard/status shows model stage and last eval |
| SL-07 | Governance and tests | Admin approval flow for taxonomy promotions and optional manual hold on ranker auto-promotion; audit log entries; CI tests for loop state machine, idempotency, registry, rollout/rollback, privacy redaction; document runbook | `pytest` covers loop transitions and failure paths; runbook describes how to pause auto-learning, rollback, and approve proposals; changemap/handoff updated |

### Phase 5 — Rollout and verification

1. Run full test suite in a dev venv (not production) plus targeted new tests; sample smoke tests against staging.
2. Deploy Phase 0/1 first behind configuration flags with backups and an offline backfill window; measure latency and storage.
3. Deploy Phase 2/3 with shadow extraction/analytics; apply backfills only after dry-run review and owner approval.
4. Enable Phase 4 in observe-only mode (train but do not promote) for 1–2 weeks; inspect candidate metrics, drift, and compute budget; then enable guarded auto-promotion.
5. Update `docs/deployment.md`, `docs/operations.md`, `docs/ingestion-workflows.md`, `docs/ml-db-production-plan.md`, `changemap.md`, and `handoff.md`/`handoff.jsonl`; commit and push each task on its own branch.

## Indicative sequencing

| Week | Focus | Exit criteria |
|---|---|---|
| 1 | PIPE-01..06 | Locking, dedupe fix, failure semantics, single migration head, scheduled jobs installed/reviewed |
| 2 | EMB-01..05 | pgvector migration, canonical model, 95%+ coverage, hybrid retrieval, embedding SLA |
| 3 | EXT-01..05 + AN-01..02 | Safe segmentation fixes, clean descriptions, source coverage, dbt/analytics + drift running |
| 4 | RNK-01..03 + SL-01 | Feature parity, interaction logging, training/eval harness, model registry |
| 5 | SL-02..07 (observe-only) | Auto-embedding live; ranker candidates trained and shadowed; taxonomy proposals generating; monitoring/rollback tested |
| 6 | Enable guarded self-learning + verification | Guardrailed promotion/rollback enabled, dashboards/alerts live, docs/audit complete |

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Auto-learning reinforces existing ranking bias | Exploration slice, position-bias handling, slice metrics, guardrails, shadow/canary before promotion |
| Bad taxonomy update spreads noise | Evidence-backed proposals, frozen golden set, frequency/confidence thresholds, admin approval for ambiguous items, reversible mappings |
| pgvector backfill locks tables or exceeds memory | Additive nullable column, batch backfill off-peak, `CREATE INDEX CONCURRENTLY`, benchmark HNSW/IVFFlat on 3k then 10x data |
| Embedding model upgrade corrupts mixed vectors | Model/version-keyed rows, dual-write/read switch, coverage check, active pointer rollback |
| Training data has PII or is too small | Redaction/retention policy, minimum positive/negative gates, skip with reason, privacy tests |
| Operator-only actions block progress | Split owner-approved deployment steps (timers, runtime installs, credentials) from code tasks; track them explicitly in changemap |

## Open owner decisions

1. Which ingestion connectors should run in production and at what cadence?
2. Keep `e5-small-v2` or evaluate a newer CPU-friendly embedding model before migration?
3. Should the ranker auto-promote when guardrails pass, or require admin approval for every promotion?
4. Duplicate policy: hide, merge/collapse, or only flag?
5. Retention window and privacy rules for serve-time interaction/outcome logs.
6. Is dbt the intended analytics layer, or should analytics remain SQL/Python-only?
