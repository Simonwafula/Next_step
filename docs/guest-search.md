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

## Indexed replay and closure checks

On 2 January 2027, PostgreSQL explained the previous cross-table predicate as a sequential scan. The search now selects matching advert and title IDs separately. An expression index covers the same cleaned description with raw fallback used by the search. Both the facet and page plans used the new 163 MB index. Before closure updates the two slow searches returned the same top five IDs as the original replay. During concurrent tests their read-only service calls took 53.30 and 25.73 seconds with embeddings disabled.

The [recheck command](runbook.md#recheck-selected-publisher-closures) confirmed all 48 distinct expired search destinations plus 98940 and 98742 from the city sample. The dry run made no updates. The apply run fetched the pages again and marked all 50. A checksum over every field except the two expiry fields was unchanged. The first live replay then yielded 48 further explicit closures. The second batch marked those 48. Both BrighterMonday IDs, 5403 and 5495, redirected twice to `/jobs` and were left unchanged. All 98 postings retained their active flags and evidence, with zero still eligible for guest search.

Both HTTPS replays below used the deployed service from the VPS with a five-result limit. Every request returned 200. Times in seconds are individual observations. Server load and the eligible catalogue varied. The earlier 93.12 and 73.84 seconds were server measurements after client timeout. The follow-up results do not establish p95 latency.

| Query | After 50 (s) | IDs in order | After 98 (s) | IDs in order |
| --- | ---: | --- | ---: | --- |
| economics degree, Excel, Nairobi | 2.18 | 89560, 89068, 87939, 86337, 85793 | 2.95 | 85770, 84028, 82718, 82386, 81374 |
| statistics graduate, SQL, Kisumu | 1.23 | 5403, 79192, 78133, 72777, 71804 | 1.35 | 5403, 71412, 70550, 69691, 69134 |
| degree in finance, CPA, Mombasa | 1.12 | 13792, 6499, 6095, 90835, 68270 | 1.25 | 66593, 25344, 18607, 16606, 99417 |
| computer science degree, Python, Nakuru | 1.02 | 85679, 84085, 82987, 78543, 77079 | 1.24 | 76969, 72305, 71412, 69691, 66250 |
| public health degree, DHIS2, Eldoret | 1.17 | 96441, 95364, 93511, 90905, 90459 | 1.07 | 90348, 88675, 88655, 88498, 85895 |
| marketing graduate, SEO, Nairobi | 1.51 | 68607, 66792, 59626, 56467, 56230 | 1.27 | 55257, 54640, 51078, 38562, 35438 |
| education degree, Moodle, Thika | 1.56 | 98595, 98047, 98007, 96728, 96620 | 1.00 | 96618, 96017, 95997, 95544, 94518 |
| psychology graduate, HRIS, Machakos | 1.48 | 58438, 31063, 11585, 5495, 97337 | 1.65 | 5495, 95460, 92483, 92409, 91279 |
| auditor, Excel, Mombasa | 15.17 | 66203, 65559, 63678, 61547, 61438 | 26.48 | 57556, 55081, 52923, 47570, 44153 |
| data analyst, SQL, Nairobi | 10.32 | 97324, 96897, 96014, 95105, 94602 | 12.14 | 94591, 94318, 94246, 93862, 93429 |

The second replay contained none of the 98 excluded IDs. The remaining two directory redirects need a separate destination-quality rule. Check links without submitting applications and preserve the historical text. The original relevance assessment does not transfer to the replacement IDs.

### Third batch and final replay

Of 48 distinct IDs after batch two, 45 carried explicit MyJobMag expiry notices in both the dry run and the fresh apply check. The two directory links and TUM posting 99417 remained unchanged. TUM returned HTTP 200 without a verified deadline in this check. Across the three batches 143 records retained active flags, publisher evidence and observation times. Zero were eligible for guest search.

All ten final HTTPS requests returned 200. None of the 143 records appeared in the 50 slots. These checks establish exclusion only. The remaining destinations still require verification, including replacement listings and the two directory redirects. Run targeted publisher checks in bounded batches and respect rate limits. Do not infer that the remaining catalogue is open from the absence of closure evidence.

| Query | Seconds | Final IDs in order |
| --- | ---: | --- |
| economics degree, Excel, Nairobi | 2.16 | 81279, 80810, 79975, 79476, 79413 |
| statistics graduate, SQL, Kisumu | 1.20 | 5403, 65575, 65060, 65002, 64654 |
| degree in finance, CPA, Mombasa | 1.07 | 99417, 99284, 99110, 99043, 98647 |
| computer science degree, Python, Nakuru | 0.94 | 65060, 64654, 63080, 62496, 62356 |
| public health degree, DHIS2, Eldoret | 1.14 | 85867, 85726, 85562, 84504, 83574 |
| marketing graduate, SEO, Nairobi | 1.13 | 31840, 31408, 29560, 29094, 20125 |
| education degree, Moodle, Thika | 1.33 | 93263, 92867, 92064, 91018, 90025 |
| psychology graduate, HRIS, Machakos | 1.35 | 5495, 91018, 85867, 85726, 85562 |
| auditor, Excel, Mombasa | 17.57 | 39901, 38116, 37997, 35743, 34210 |
| data analyst, SQL, Nairobi | 20.84 | 93078, 92957, 92820, 92815, 92350 |

### Directory verification on 2 January 2027

Release `c3e174e` checked the 44 distinct IDs from the third replay. Both the dry run and the apply check saw 40 explicit MyJobMag expiry notices and two permanent BrighterMonday redirect chains ending at the jobs directory. ID 99284 lacked confirmed expiry evidence and 99417 was outside the supported publisher set. Neither was changed.

For 5403 and 5495, the deployed detail API returned HTTP 200, `listing_redirected=true`, `publisher_expired=false` and no action. The two public application redirects returned 400 without a Location header. The deployed detail script matched the release. A separate application or source link can restore a usable destination. See [publisher rechecks](runbook.md#recheck-selected-publisher-closures).

All 185 affected records remain active for historical analysis, including 183 confirmed closures and two directory redirects. All ten HTTPS searches from the VPS returned 200. None of those 185 IDs occurred in the 50 result slots. These are individual timings. The new destinations still require availability and relevance review.

| Query | Seconds | IDs in order |
| --- | ---: | --- |
| economics degree, Excel, Nairobi | 2.78 | 78780, 76138, 75903, 75814, 75600 |
| statistics graduate, SQL, Kisumu | 1.02 | 63944, 59531, 55332, 50019, 47761 |
| degree in finance, CPA, Mombasa | 1.21 | 99417, 99284, 98646, 98596, 97783 |
| computer science degree, Python, Nakuru | 0.97 | 62285, 59099, 58628, 58485, 57435 |
| public health degree, DHIS2, Eldoret | 1.00 | 83435, 82809, 82790, 82729, 82512 |
| marketing graduate, SEO, Nairobi | 1.02 | 16291, 14891, 12658, 4164, 99289 |
| education degree, Moodle, Thika | 0.92 | 89910, 89849, 89701, 89682, 89585 |
| psychology graduate, HRIS, Machakos | 0.93 | 83435, 82790, 82729, 82512, 81637 |
| auditor, Excel, Mombasa | 36.35 | 33021, 20790, 19811, 15468, 12364 |
| data analyst, SQL, Nairobi | 14.06 | 91920, 91762, 91703, 91647, 91474 |
