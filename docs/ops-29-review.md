# Task and branch review, 31 December 2026

The baseline for this review was GitHub main at `e4acf96`. The live checkout had additional profile and T-209 changes. Integration used a separate worktree. No deployment, service restart, migration, data repair or outbound notification was performed.

## Management directories

On 31 December at 06:41:38 UTC the configured application PostgreSQL database reported schema `d0e1f2a3b4c5` and snapshot `129784:129784:`. All six checks used one read-only repeatable-read transaction. The [management definitions](management.md) specify the counting rules. Compare the service outputs with independent sets of IDs from the underlying tables. Exclude a posting only for a merged mapping to another ID. Count a pending mapping to another ID separately and keep the posting in inventory.

| Check | Reconciliation |
| --- | --- |
| MGT-00 overview | All nine overview counts matched. Of 99,252 active postings, 98,313 had a named company, 93,511 had a city or region, 99,252 had a standardized title and 62 had a positive salary bound. The missing-field filters returned 939, 5,741, 0 and 99,190 respectively. |
| MGT-01 companies | All 14,075 organization records matched their retained and active posting counts. 14,021 were named and hiring, 53 had no retained posting and 0 employer accounts were linked. Another 1,045 retained postings lacked an organization, including 939 active. |
| MGT-02 vacancies | 99,252 active + 206 inactive + 0 merged = 99,458 indexed. The 11,008 pending matches are already included. For three recent active directory entries, the detail source and listing URL matched their stored source and URL. External availability is separate. |
| MGT-03 roles | 68,329 distinct active roles after trimming and lowercasing. Their active totals summed to 99,252. The first 100 groups also matched independently by title. No active vacancy lacked a standardized title. |
| MGT-04 requirements | All 2,225 skill groups and 6 education groups matched distinct posting ID sets. 95,782 active postings had a skill and 96,570 had education. The leading skill's five co-occurrence counts were 34,722, 22,542, 22,433, 21,588 and 20,491. Each matched both the set intersection and the two-skill inventory filter. |
| MGT-05 market report | The June–August and September–November 2026 windows each had 0 retained postings first seen. Both date filters returned 0, with a change of 0 and no rankings. All 12 monthly counts matched independent UTC first-seen buckets. Only January had records in that history. |

An additional read-only check at 06:47:59 UTC (snapshot `129786:129786:`, same overview totals) compared December 2025 with January 2026. The report, independent counts and inventory filters agreed on 0 and 100 postings, a change of +100. One source accounted for all 100. Neither window supported a title or skill ranking. The [synthetic market tests](../backend/tests/test_management.py) cover populated rankings and filtered drill-downs. First-seen counts measure when records entered the catalogue. They cannot establish a change in hiring activity.

An initial paginated check exceeded a 12-second statement timeout on the second role page. The completed comparison fetched each grouped directory in one service call and used a 60-second statement limit. This verified counts only. Include the role query in M-06 performance checks. PLAN-1.2 covers access by designated staff.

## Scheduled pipeline

OPS-27.1 compares the service journal with the `pipeline_incremental` entries in `processing_log.results.details.audit`. The restart was on 27 December at 18:11:52 UTC.

| UTC run and ID | Seconds | Sites / pages / inserted | Processed in / out | Deduplication in / out | Mean quality / skill confidence |
| --- | ---: | --- | --- | --- | --- |
| 27 Dec finished 18:11:34 · `f2c11120ed8e4aad97c1e6df69685d17` | 438.68 | 4 / 16 / 0 | 0 / 0 | 0 / 0 | 0.6989 / 0.7053 |
| 28 Dec started 00:00:12 · `a24fd9e690cd431ea5f9290eb912a7f9` | 247.79 | 4 / 16 / 0 | 0 / 0 | 0 / 0 | 0.6989 / 0.7053 |
| 28 Dec started 06:01:47 · `f5b14cc11b7840249f2fefbd6f929397` | 522.77 | 4 / 16 / 11 | 11 / 11 | 11 / 11 | 0.6993 / 0.7054 |

The first run after restart had no new work. The next run created 43 skill links and processed 11 jobs with mean quality 0.8309. The flag policy found, merged and resolved zero duplicates on all three runs. Pending map rows grew from 3,991 to 4,002 while links to other postings stayed at 812. Confidence averages above cover the catalogue at run time, with 3,785 then 3,796 quality scores and 15,506 then 15,549 skill scores. No backfill was performed or recommended on this evidence.

All three audit rows recorded zero failures. The journal showed DNS retries for Runinga and zero listings at midnight, even though the scraper reported success. Review source failure reporting under TODO-F11. The separate incremental ingestion service timed out on 31 December, so check that under GOV-01.1 before changing scheduling. The weekly ranker rejected the candidate at NDCG@10 0.6008 against 0.8047 for similarity sorting. The candidate was not promoted.

## Vacancy links

EXTRACT-02 repeated the [saved-page comparison](vacancy-extraction-review.md#replay-on-28-december-2026) for 3990 and 3991. Both parsed employers, Nairobi, full time, publication on 26 December and the correct publisher application IDs. The saved API results showed seven and two years of experience respectively. Only 3991 displayed a closing date, 8 January. Replacing each valid link with a different job ID returned the original listing in both cases. [Negative cases](../backend/tests/test_vacancy_details.py) include a different host, unrelated section, second vacancy and canonical mismatch. Keep other live layouts under EXTRACT-01 and the final employer destinations under AUD-15.

## Extractor configuration

The configured site mode is `SKILL_EXTRACTOR_MODE=patterns`. All 1,042 SQLite tests passed with this setting. When this variable is absent and SkillNER is installed, the default hybrid extractor changes the results. The first SQLite run passed 1,036 tests and failed six. The reservation audit missed sales evidence in company copy, a training skill pointed at the wrong text, and four source cases returned an extra SQL alias. Keep EXTRACT-04 and EXTRACT-05 open. Reproduce with `SKILL_EXTRACTOR_MODE=hybrid` on the vacancy detail and extraction quality tests before changing the site mode. The offline drift comparison consumes recorded counts and does not change extraction.

Update, 1 January 2027: branch `feat/EXTRACT-04-hybrid-evidence` fixes all six failures. SkillNER matches now map its transformed-text token offsets back to the original source, so stored evidence and spans agree; `sql (programming language)` canonicalises to `sql`; and publisher-only sales and marketing stays excluded. The full 1,144-test backend suite passes in both `patterns` and `hybrid` with isolated SQLite, and the frozen T-209 pattern gate remains exit 0. The site still uses `patterns`; keep both rows open pending branch review and merge, the remaining layout checks, and the per-source audit comparison.

## Branch decisions

- Four GitHub branches already belonged to main. Their tips were EXTRACT-01 at `72285a1`, EXTRACT-04 at `e2414b3`, EXTRACT-05 at `6d6c3ba` and the integration at `e4acf96`. All four were removed with exact tip checks. Git also removed 26 merged local names, including these four. Clean worktrees retained their original commits and files.
- ML-EVAL-12 at `c633468` adds the offline comparison of saved audits. The command does not schedule alerts. It reports ambiguous skills and ranking quality as unavailable.
- Keep the advisory resource branch separate pending reuse decisions. Preserve T-209 and all worktrees with uncommitted edits. M-06 depends on the M-08 build draft. M-06 and M-09 have further local edits.
- Review the [migration dependencies](../PLAN.md#draft-migration-dependencies) before merging seeker features. TODO-F04 depends on TODO-F03. TODO-F05 includes both. The alert and reminder drafts send email before committing the delivery record. A rollback after a successful send could allow a duplicate on retry. Test this case and competing deliveries with fake senders before enabling either schedule.

## Public copy

The tracked frontend uses the PNG logo. No tracked frontend caller referenced the SVG logo or the legacy api.js, auth.js, config.js or search.js scripts. External use remains unverified. Keep the files pending that check.

The homepage promises notifications although only saved alerts are integrated. The beta page advertises a CV builder, interview preparation, trial and founding pricing. The dashboard promises lifetime premium. Current code supports reviewed CV import, application tracking and beta signup. Verify the offer with the owner and align the claims with actual delivery under T-UI-090. See the [feature inventory](feature-review.md).
