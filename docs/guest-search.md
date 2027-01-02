# Guest search evidence

## GUEST-01 baseline

[Baseline run](https://github.com/Simonwafula/Next_step/actions/runs/50805876236) on `1637cb0ca1ef804bd9c046846aced15634866df8` uses the search code from `3f2f0e630895ec06b813aff6d1b09998526081ff`. Snapshot `guest_catalogue.py` defines 100 synthetic, active Kenyan vacancies. Each query has five full matches and five deliberately newer near misses. Other groups can compete for the same career. This is a stress test of relevance against recency, not a sample of production traffic.

Count distinct vacancies matching the labelled role, skill and city in the first five, counting empty positions as misses. Separately check each displayed destination against the active fixture for its ID, resolving local redirects without contacting employers. A listing or application specific to the vacancy counts. No live listings were checked and external availability is unverified.

| Query | First five IDs | Relevant / 5 | Fixture links reached / checked |
| --- | --- | --- | --- |
| economics degree, Excel, Nairobi | 1009, 1008, 1007, 1006, 1005 | 0 | 5/5 |
| statistics graduate, SQL, Kisumu | 1009, 1008, 1007, 1006, 1005 | 0 | 5/5 |
| degree in finance, CPA, Mombasa | 909, 908, 907, 906, 905 | 0 | 5/5 |
| computer science degree, Python, Nakuru | 409, 408, 407, 406, 405 | 0 | 5/5 |
| public health degree, DHIS2, Eldoret | 509, 508, 507, 506, 505 | 0 | 5/5 |
| marketing graduate, SEO, Nairobi | 609, 608, 607, 606, 605 | 0 | 5/5 |
| education degree, Moodle, Thika | 709, 708, 707, 706, 705 | 0 | 5/5 |
| psychology graduate, HRIS, Machakos | 809, 808, 807, 806, 805 | 0 | 5/5 |
| auditor, Excel, Mombasa | None | 0 | 0/0 |
| data analyst, SQL, Nairobi | None | 0 | 0/0 |

Total 0/50 relevant slots and 40/40 fixture links. Ten slots were empty. No unresolved fixture links.

Reproduce from the repository root in a test environment with `DATABASE_URL=sqlite:// NEXTSTEP_DISABLE_TRANSFORMERS=1 PYTHONPATH=backend python backend/tests/guest_catalogue.py`.

## After GUEST-02 to GUEST-04

[Verification run](https://github.com/Simonwafula/Next_step/actions/runs/50808079996) with the same fixture definitions, timestamps and query order. Every eligible row competes before the page limit for combined degree, skill and place queries. Explicit location and county filters take precedence over inferred places. City matches sort first, then skill count, then recency and job ID. Simple keyword queries retain their existing ranking.

| Query | First five IDs | Relevant / 5 | Fixture links reached / checked |
| --- | --- | --- | --- |
| economics degree, Excel, Nairobi | 104, 103, 102, 101, 100 | 5 | 5/5 |
| statistics graduate, SQL, Kisumu | 204, 203, 202, 201, 200 | 5 | 5/5 |
| degree in finance, CPA, Mombasa | 304, 303, 302, 301, 300 | 5 | 5/5 |
| computer science degree, Python, Nakuru | 404, 403, 402, 401, 400 | 5 | 5/5 |
| public health degree, DHIS2, Eldoret | 504, 503, 502, 501, 500 | 5 | 5/5 |
| marketing graduate, SEO, Nairobi | 604, 603, 602, 601, 600 | 5 | 5/5 |
| education degree, Moodle, Thika | 704, 703, 702, 701, 700 | 5 | 5/5 |
| psychology graduate, HRIS, Machakos | 804, 803, 802, 801, 800 | 5 | 5/5 |
| auditor, Excel, Mombasa | 904, 903, 902, 901, 900 | 5 | 5/5 |
| data analyst, SQL, Nairobi | 1004, 1003, 1002, 1001, 1000 | 5 | 5/5 |

Total 50/50 relevant slots and 50/50 fixture destinations. No unresolved fixture links. No live employer sites were contacted. These counts measure the deliberately constructed ordering cases only.

## Guest checks for AUD-15

Run `node backend/tests/seeker_flows.cjs` and `PYTHONPATH=backend python backend/tests/seeker_browser.py` with Chrome and the development dependencies. The browser uses temporary SQLite, checks the guest paths before sign-in, and follows the account flow at mobile and desktop widths.

- For a degree and a keyword query, confirm the skill and duty station are supported by the advert. Verify publisher dates where available and “First seen by NextStep” otherwise. Neither date should appear if both are missing.
- Verify Apply for a distinct form, View listing for the source fallback and no action without a usable target. Read each public redirect without submitting an application.
- For live verification, record a dated catalogue snapshot and repeat the ten queries. Inspect each visible link for a specific vacancy still accepting applications. Record unavailable, expired and unverified destinations separately. Do not infer live availability from a successful redirect.

## Catalogue review on 31 December 2026

At 17:11:43 UTC, a single read-only PostgreSQL repeatable-read snapshot `130497:130497:` held 99,279 active records through ID 99485. The latest discovery time was 12:05:54 UTC. Ran `search_jobs(q=query, limit=5)` on the pre-expiry implementation with transformers disabled. These combined queries use SQL preferences. No browser analytics or application submissions were generated. This measures the catalogue and ranking code, not deployed page behaviour.

I counted a single vacancy in a related occupation with the requested skill as a distinct term and the requested city as duty station. I reviewed role, skill and location separately from the ranking score. Finance, business analysis and research count for economics. Legal operations does not. Business intelligence counts for data analysis. A financial accountant does not count as an auditor. Roundups with several jobs cannot establish all three criteria for one role. The role judgement does not establish degree eligibility.

| Query | IDs in rank order | Relevant / 5 | Expired | Directory | Open |
| --- | --- | ---: | ---: | ---: | ---: |
| economics degree, Excel, Nairobi | 92809, 91749, 91509, 91229, 89929 | 4 | 5 | 0 | 0 |
| statistics graduate, SQL, Kisumu | 82830, 58031, 5403, 96737, 90424 | 0 | 4 | 1 | 0 |
| degree in finance, CPA, Mombasa | 62907, 47886, 31307, 18416, 17172 | 5 | 5 | 0 | 0 |
| computer science degree, Python, Nakuru | 51810, 95530, 95371, 94035, 90424 | 0 | 5 | 0 | 0 |
| public health degree, DHIS2, Eldoret | 98810, 98773, 98170, 96779, 96492 | 0 | 5 | 0 | 0 |
| marketing graduate, SEO, Nairobi | 89803, 83905, 70678, 70149, 70043 | 5 | 5 | 0 | 0 |
| education degree, Moodle, Thika | 38024, 12885, 10464, 98912, 98884 | 0 | 5 | 0 | 0 |
| psychology graduate, HRIS, Machakos | 52928, 96378, 85785, 83961, 66221 | 0 | 5 | 0 | 0 |
| auditor, Excel, Mombasa | 95650, 93379, 91643, 84891, 73446 | 0 | 5 | 0 | 0 |
| data analyst, SQL, Nairobi | 99093, 98715, 98225, 98086, 97862 | 2 | 5 | 0 | 0 |
| **Total** | **50 slots** | **16** | **49** | **1** | **0** |

All 50 actions led to listings. There were 49 distinct destinations because 90424 appeared twice. The 48 MyJobMag pages returned HTTP 200 and carried an explicit expiry notice in `#expired-suggestion-jobs`, outside the advert body. ID 5403 led to the BrighterMonday jobs directory. The vacancy there could not be verified. No other destination was unresolved. None of these slots established an open vacancy. This is a targeted top-five check and cannot estimate expiry across the full catalogue.

Retain all source records for modelling and trend analysis. [Publisher evidence](vacancy-extraction-review.md#publisher-review-on-31-december-2026) can exclude confirmed closures from current search. Existing records require a new observation. Repeat this exercise after rollout and report the new top five, including any empty slots.

## Live replay on 2 January 2027

At 08:11 UTC on release `dbc3ba8`, the ten queries above produced the same 50 ranked IDs, including the repeated 90424. The first eight requests returned five results each over public HTTPS from the VPS. The last two exceeded the 60-second client timeout. Server logs reported HTTP 200 after 93.12 seconds for “auditor, Excel, Mombasa” and 73.84 seconds for “data analyst, SQL, Nairobi”. Their ordered IDs came from the corresponding anonymous serving records. During the second request PostgreSQL was still running the facet query after 40 seconds. Profile that query separately from the final ranking step under M-06.

The same relevance rubric gives 16/50. Rechecked all 49 distinct destinations. The deployed MyJobMag expiry parser matched an explicit publisher notice on 48 HTTP 200 pages representing 49 slots. BrighterMonday 5403 redirected twice to `/jobs`. **Zero of 50 slots established an open vacancy.** The deployed exclusion requires a stored observation. This read-only review did not update historical rows. Recheck publisher evidence before applying any closures, retain the original records and repeat the ten searches on the replacements.

### Four-city snapshot

At 08:10:28 UTC PostgreSQL repeatable-read snapshot `132937:132937:` contained 99,305 active rows, zero with an expiry observation. The latest first-seen time was 31 December at 18:02 UTC. Counts below group exact case-insensitive city names and count distinct canonical IDs, falling back to the posting ID for unmapped rows. The seven-day column counts groups with at least one recent discovery.

| City | Active rows | Distinct active groups | First seen within seven days | Newest three posting IDs |
| --- | ---: | ---: | ---: | --- |
| Nairobi | 80,074 | 73,392 | 73,288 | 99511, 99510, 99509 |
| Mombasa | 1,803 | 1,713 | 1,695 | 99493, 99442, 99394 |
| Kisumu | 1,020 | 992 | 966 | 99437, 99290, 98940 |
| Nakuru | 623 | 602 | 597 | 99312, 99287, 98742 |

Checked the three newest rows per city separately. JobWebKenya displayed 19 January 2027 closing dates for [99510](https://jobwebkenya.com/jobs/transport-manager-diageo-2/), [99509](https://jobwebkenya.com/jobs/community-civil-society-engagement-ccse-manager-kenya-villagereach/) and [99493](https://jobwebkenya.com/jobs/senior-investments-analyst-jubilee-insurance/). Employer acceptance remains unverified. MyJobMag explicitly marked 98940 and 98742 expired. BrighterMonday 99437 timed out and returned 502 on retry. The other six lacked a confirmed closing date in this check. Citywide open counts remain unknown. The sample cannot establish an open rate.
