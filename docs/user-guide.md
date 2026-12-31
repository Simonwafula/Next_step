# NextStep User Guide

CV upload and reviewed import shipped on 27 December 2026 in [OPS-27](../PLAN.md#completed-work).
This guide describes what the live product actually does. For the detailed evidence and gaps, see
[`docs/feature-review.md`](feature-review.md). Earlier versions of this guide described planned or mock tools (CV builder, cover letters, WhatsApp alerts, Career Insights page) as if they were live; those claims have been removed.

## What NextStep is

NextStep is a Kenyan job search and career intelligence site. It collects job postings, removes duplicates, normalizes roles and skills, and helps you search by job title, skill, course, or degree, with location and experience filters.

## Using NextStep without an account

1. Open the homepage.
2. Enter what you know in the search box:
   - a job title (`Data Analyst`),
   - a skill (`Excel`, `Python`),
   - a degree or field (`economics degree`), or
   - a sentence (`I studied economics with Excel in Nairobi`).
3. Optionally add a location (`Nairobi`, `Mombasa`, `Kisumu`, ...) and experience level.
4. Review results:
   - each card shows the employer/location when known, source and posting dates, match reasons when supported by the advert, and a link to the job detail page;
   - the action button says **Apply** when a specific application destination is available, **View listing** when only the source page is available, and is omitted when neither destination is usable;
   - **Save** and **Save search** prompt you to sign in.
5. Open a job to see its public detail page, description, skills, salary (if stated), publisher date, and source/application action.
6. **Apply** goes through `/r/apply/{job_id}`, which logs the click and sends you to the employer's listing or application page.

## Creating an account

- Sign up with email and password. You can optionally add top skills and a preferred location during signup.
- Sign in with Google is available when configured by the site operator.
- You can sign in, refresh your session automatically, sign out (from homepage, dashboard, or account menu), and reset your password.
- Password reset requires email service. When it is unavailable, try again later. For configured mail, the same message appears for every address to keep account membership private.

## Signed-in seeker dashboard

The dashboard has five sections:

- **Market**: your profile's market fit, including match distribution, missing skills, top counties, and top industries.
- **Matches**: recommended jobs, saved roles, and quick counts.
- **Tracker**: applications by stage (saved, applied, interview, offer, rejected), with cards you can move between stages.
- **Plan**: profile completion checklist, activity feed, 7-day momentum chart, AI career advice field, and the upgrade button if you are on the free plan.
- **Profile**: your profile summary, inline editing form, **Import your CV**, notifications and account privacy controls.

### Profile editing

You can edit:
- full name and phone number (Kenyan numbers such as `0712 345 678`; saved as `+254712345678`),
- current or target role,
- experience level (`entry`, `junior`, `mid`, `senior`, `lead`, `executive`, `director`),
- education,
- top skills (comma separated; saved as weighted skill entries),
- certifications (comma separated),
- preferred locations (comma separated; up to 10),
- expected monthly salary in KES or USD, as a minimum and maximum (optional),
- career goals,
- LinkedIn URL (must be a `linkedin.com` link) and portfolio or website URL (any `https` address).

If a value is not valid, the form shows the reason and nothing is saved. There is **no LinkedIn import/sync** yet.

### Suggestions from current postings

The **Profile** tab shows suggestions built from active job postings seen in the last 60 days:
- roles hiring now, in-demand skills you have not listed, and where postings are,
- how many new postings arrived this week and how many mention your role,
- a posted salary band for your role, shown only when stored postings support it.

Each suggestion shows how many postings it is based on, and small counts are marked "few". Click a chip to add it to your form. The CV import preview shows the same chips. These are counts from the job board, not predictions about your chances.

### CV upload and import

On the dashboard **Profile** tab, use **Import your CV** to upload a PDF, DOCX, or TXT file (maximum 2 MB):

- The file is read in memory only. The raw file and full text are not stored or published.
- You review and can edit the extracted full name, current/target role, experience level, education, skills, preferred locations, career goals, LinkedIn URL, and portfolio URL before saving.
- Detected work experience, projects, and certifications are listed as evidence suggestions. Tick the ones you want and choose **Apply to profile**.
- Applying updates your profile, adds new evidence items with a review provenance record, and skips evidence already on your profile (so retrying is safe). **Discard preview** writes nothing.
- Scanned PDFs (no text layer), password-protected PDFs, malformed files, unsupported types, and files over 2 MB are rejected with a message; no OCR is available.
- The upload is available to any signed-in seeker. The older manual `/api/users/evidence` endpoints remain Professional-gated backend-only routes.

### Saved roles and applications

- Save a job from search results or job detail; review/remove saved roles on the dashboard or homepage account view.
- Add applications from search results; update their stage from the Tracker.
- Application fields such as notes, interview dates, and feedback exist in the API/model, but the current UI only exposes stage movement.

### Job alerts

These controls are pending rollout. Choose **Save search**, enter your query and select an hourly, daily or weekly window. **Preview matches** shows recent matches and up to five examples without saving. If the list is empty, check the explanation and adjust the window or filters.

Alerts start in-app only, including existing alerts. Check the email box when saving or choose **Email me matches** on a saved alert. Email requires verification and configured mail service. **Unsubscribe from email** keeps in-app matches active. The link in a message pauses the alert and turns off email. You can resume in-app alerts or delete the alert. WhatsApp alerts are unavailable.

### Account privacy

In **Profile**, verified users can request account deletion and confirm the request. This pauses alerts and withdraws email consent immediately. Your account remains active while an administrator reviews the request. You can withdraw it and resume alerts individually. Email requires a new opt-in. After manual approval, sign-in is disabled and your profile, applications, saved jobs, activity and alerts are removed. Completed payment records remain for reconciliation. Operators must reapply approved removals when restoring a backup.

### Notifications

The dashboard Profile tab lists your newest in-app notifications with unread markers and per-channel delivery status (in-app, email sent/failed/not configured). Use **Mark read** on one notification or **Mark all read**; read state is saved to your account.

### Career tools (Professional plan)

These pages require a signed-in Professional subscription:

- **Skills gap scan** (`skills-gap-scan.html`): enter a target role to see match percentage, missing/matching skills, project ideas, a 30/60/90-day action plan, and data-provenance/salary-sample notes. It shows an upgrade prompt if you are not subscribed.
- **Career pathways** (`career-pathways.html`): explore a role's skills, certifications, salary ladder, employers, learning resources, and project ideas. Where market baselines are thin it shows curated editorial guidance and notes.
- **AI career advice** (dashboard Plan tab): asks a configured AI provider for practical advice based on your profile. If no provider key is configured, it returns "AI career advice is not configured yet." Depending on provider region/availability it may also fall back to an apology message.

AI **CV builder**, **cover-letter generator**, and **interview question** tools are not live; the old `career_tools_service.py` is mock/unrouted and is not exposed on any page.

## Premium subscription and payment

- Upgrades use **Paystack hosted checkout** for card and mobile-money payments.
- Clicking upgrade starts a pending order and sends you to Paystack. After payment you return to `payment-callback.html`, which checks `/api/payments/paystack/status` for your order; signed Paystack webhooks also confirm payment server-side.
- One successful order grants 30 days of Professional access once, with duplicate/concurrent confirmations prevented. Cancelled or failed payments grant nothing.
- Annual/other plan values come from `/api/users/subscription/plans`; the current dashboard upgrade button uses the Professional monthly plan. If keys are not configured, checkout explains that paying is unavailable rather than creating an order.
- Refunds/disputes and mismatched payments require manual review through support.

**Operator check:** live Paystack test/live-mode card and M-Pesa transactions are still a production verification item.

## Beta program

- The beta signup page (`beta.html`) registers you in the first 50 spots. The confirmation message comes from the server and does not promise an email/WhatsApp that is not sent.
- The beta progress panel on the dashboard shows your engagement, profile status, jobs viewed, and applications tracked.
- Beta admins can view metrics, funnel, roster, and activity in `beta-admin.html`.
- Promised welcome emails/WhatsApp messages, lifecycle nudges, self-reported `jobs_secured`, and automatic lifetime-premium rewards are **not implemented**.

## What is not a seeker-facing feature yet

- LinkedIn import/sync or OAuth.
- Google/Outlook calendar scheduling or interview reminders.
- WhatsApp job alerts or WhatsApp bot interaction (the inbound webhook is not publicly proxied; outbound is limited to configured admin alerts).
- Assessment tests, manual candidate evidence management (evidence is added through CV import, but the separate evidence endpoints have no UI), verification badges, and employer shortlist/rating tools (backend APIs exist without seeker/employer pages).
- The old "Career Insights" chart page (backend `/api/career-insights/*` routes remain, but no page links to them).
- Public API keys or partner integrations.

## For operators and admins

- Admin console (`admin.html`) and management directory (`management.html`) require a verified admin account (provisioned through the operator bootstrap flow). They cover sources/coverage, ingestion runs/controls, dedup/taxonomy/moderation, analytics, users/billing, audit logs, and company/vacancy/role/requirement/market views.
- Scheduled jobs are systemd timers in `deploy/systemd/`; see `docs/deployment.md` and `docs/runbook.md`.
- Payment setup and test checklist: `docs/payments.md`.

*Last updated: 2026-12-29*
