# NextStep Production Readiness Plan

Goal: get nextstep.co.ke to a production MVP where a student/career person can
create an account, be matched to their degree and skills, and get notified when
a qualifying role appears — with skills-gap scan, career pathways, and salary
insights available (free + paid tiers).

## Current state (~60% to MVP)

- Plumbing is built: auth (email + Google OAuth), scraping (BrighterMonday/
  Indeed/LinkedIn), cleaning/normalization, dedupe (MinHash), embeddings (e5
  with `query:`/`passage:` prefixes), job/skill/org/location models,
  `UserProfile`, `JobAlert`, `UserNotification`, `PaymentOrder`,
  `SearchServingLog`, MVIL baselines, ranking trainer + gate, retraining loop,
  LMI salary-from-data, skills-gap scan, career pathways, admin guardrails.
- DS-07/DS-08/DS-09/DS-12 committed on `feat/DS-12-unified-labels-admin-report`
  (not merged/deployed). AUD-08 order model + fulfilment done. AUD-09 Stripe
  signature verification done (code + test); real Stripe Checkout Session
  creation still a placeholder URL. Pesapal checkout works in sandbox.
- Gaps blocking users from getting insights: (a) premium tools gated behind an
  incomplete Stripe checkout, (b) salary coverage thin (~2/3,072 jobs have
  salary), (c) no SEO (no meta descriptions on tool pages, no robots.txt/
  sitemap.xml, no job-detail/role/county landing pages), (d) ODPC legal pages
  missing, (e) admin not yet bootstrapped in production (ADMIN_EMAILS unset).

## Phase 1 — Critical unblockers (deploy first)

| # | Item | Why | Owner |
|---|------|-----|-------|
| 1.1 | AUD-09: real Stripe Checkout Session creation (replace placeholder URL) | Paid access to skills-gap/career-pathways can't complete for Stripe users | Kilo |
| 1.2 | Admin bootstrap: set ADMIN_EMAILS, each admin signs in with Google, run `verify-admin`, restart | No verified admins → admin routes unreachable | Operator |
| 1.3 | AUD-01: decide on `frontend/assets/analysis_outputs/` (15 recruiter emails + 3 phones) | Privacy/data-exposure decision | Operator |
| 1.4 | AUD-10: live browser sign-out check (sign out → reload → /api/auth/me = 401) | Verify sign-out works in production | Kilo + operator |
| 1.5 | AUD-15: end-to-end guest journey (search → save → apply → redirect → checkout → sign-out) | Verify the core promise works live | Kilo + operator |

## Phase 2 — Matching & insights quality

| # | Item | Why |
|---|------|-----|
| 2.1 | Deploy DS-01 embedding backfill (`cli embed --force`) + enable semantic mode | Stored vectors are unprefixed; semantic search degraded |
| 2.2 | Deploy DS-02 salary-from-data (sample_size, confidence, p25/p75) | "Expected pay range" in skills-gap scan is thin/heuristic |
| 2.3 | Wire `personalized=true` search param (routes.py:111 P0.3 note) | Dashboard market-fit should reflect the signed-in profile |
| 2.4 | Confirm DS-06 seniority label is resolved by DS-12 canonical labels branch | Avoid label leakage in ranking |

## Phase 3 — User-facing insights delivery

| # | Item | Why |
|---|------|-----|
| 3.1 | Homepage: show value on load (featured/recent jobs render without requiring a search) | First-time guests see "Loading jobs…" then nothing until they search |
| 3.2 | Pesapal live checkout end-to-end with real merchant credentials | Kenya's primary payment rail; go live after AUD-08 |
| 3.3 | Job-alert delivery: verify email/WhatsApp send + county/sector dedupe | "Get notified when a qualifying role appears" |

## Phase 4 — Ops & compliance

| # | Item | Why |
|---|------|-----|
| 4.1 | ODPC compliance: privacy policy, consent checkbox on signup/alerts, account-data deletion | Kenya Data Protection Act (2019) |
| 4.2 | Cold start: seed 500–1,000 active verified listings across Nairobi/Mombasa/Kisumu/Nakuru; auto-filter expired deadlines | Avoid empty-state on launch |
| 4.3 | Pipeline logging: rows in/out, dupes removed, confidence stats, runtime (AGENTS.md) | Reproducible, auditable runs |

## Phase 5 — SEO

| # | Item | Why |
|---|------|-----|
| 5.1 | Meta descriptions + Open Graph + canonical URL on index.html, skills-gap-scan.html, career-pathways.html | Tool pages lack descriptions; Google only indexes landing page |
| 5.2 | robots.txt (disallow admin/auth/utility pages) + sitemap.xml (public pages) | Control crawling; help Google discover public pages |
| 5.3 | Job detail pages + `JobPosting` structured data (datePosted, hiringOrganization, jobLocation, baseSalary, employmentType) | Individual vacancies aren't indexable today |
| 5.4 | Role family + county landing pages (e.g. /careers/data-analyst/, /jobs/nairobi/) | Capture long-tail Kenyan job searches |

## Definition of Done (every item)

- ruff check + ruff format --check clean on `backend`
- `pytest backend/tests` passes (with `DATABASE_URL=sqlite://`)
- `node --check` on any edited frontend JS
- changemap.md entry with status + checks + tests run
- Feature branch pushed to origin; remote HEAD confirmed before starting next item

## Execution order

Start with Phase 5 item 5.1 (SEO foundation) — concrete, no credentials required, unblocks discoverability. Then 1.1 (Stripe checkout). Then 2.1/2.2 (embedding + salary deploy). Then 3.1 (homepage value on load).
