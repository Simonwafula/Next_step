# Where vacancy details are lost

27 December 2026 · [Master register](../PLAN.md#extraction-and-model-evaluation) · Reviewed code at `cc06c1d`

**Fix the inputs before tuning thresholds.** Both pages contain separate lists for duties and candidate qualifications. The stored descriptions join them with employer biographies, site warnings and promotions. The detail API returns empty requirements for both. Reading the duty list separately let the same task extractor return ten statements for the ten Red Cross bullets. A higher skill cutoff cannot reconstruct a missing list.

## Compare what a seeker should see

The following summaries are an independent reading of the public adverts, pending human adjudication for benchmark use. They are paraphrases. The second case is the preceding processed MyJobMag ID with substantial text. Two cases expose failure modes but cannot measure overall accuracy.

### Front Office Assistant · 3991

[Kenya Red Cross Society advert](https://www.myjobmag.co.ke/job/front-office-assistant-kenya-red-cross-society-1) · [Next Step detail API](https://nextstep.co.ke/api/jobs/3991)

| Field | Source-based reading | Stored or served on 27 December |
| --- | --- | --- |
| Role and dates | Nairobi, full-time administration. Published 26 December 2026, closes 8 January 2027. | Employer correct. Location, tenure and publication date null. Detail response has no closing-date field. |
| Clean description | Run reception, manage calls and correspondence, book meetings, coordinate purchasing and stock, and maintain confidential visitor records. Ten distinct duty bullets. | Two stored task statements. The 3,036-character raw description became 3,035 characters with zero line breaks. The site warning and CV promotions remain. |
| Requirements | Related bachelor's degree, two years as an administrative assistant and evidence of ongoing professional development. | Bachelor stored. Two years recorded internally without the role context in the numeric field. API requirements null. No separate experience field in the response. |
| Skills | Reception, oral and written communication, reporting, multitasking, organization and database use. Eight source bullets include one repetition. | Communication and procurement have support. Inventory prompted a broader logistics tag. HR came from “recruitment”. Front-office operations and database use are absent from the four returned tags. |
| Application | The application section links to a MyJobMag intermediary naming the Red Cross recruitment site. | Listing fallback only. The current link parser also returns no destination. |

### Reservations Manager · 3990

[COREcruitment advert](https://www.myjobmag.co.ke/job/reservations-manager-luxury-safari-and-inbound-travel-corecruitment-ltd) · [Next Step detail API](https://nextstep.co.ke/api/jobs/3990)

| Field | Source-based reading | Stored or served on 27 December |
| --- | --- | --- |
| Role | Full-time in Nairobi. Lead reservations teams, manage complex travel bookings, work with partners and improve service. | Employer correct. Location and tenure null. Six stored task statements. All 1,597 cleaned characters are on one line. |
| Requirements | At least seven years in a relevant travel role, leadership, East African destination knowledge, Tourplan or equivalent, and WETU. Sector qualification preferred. | Seven years detected internally. Requirements null. Bachelor comes from the publisher's broad qualification category. Keep that category separate from the employer's preference. |
| Skills | Reservation systems, leadership and destination knowledge. | Sales, marketing and HR returned. No Tourplan or WETU. The travel context also matters for disambiguating Safari. |
| Application | A publisher intermediary names the recruiter's site. | Listing fallback. The parser again misses the application link. |

Neither intermediary was followed to a final employer form. Check live availability separately under AUD-15. Avoid treating a redirect as a completed application.

## What the replay isolated

The review compared the public HTML with the corresponding database fields in a read-only transaction and the local HTTPS job-detail responses. Both raw text lengths matched what the current scraper produced. This checks length only. Stored outputs predate the latest integration. Replays ran outside the service with DATABASE_URL set to SQLite. The catalogue queries used read-only PostgreSQL transactions.

| Stage | Red Cross | Reservations | Interpretation |
| --- | ---: | ---: | --- |
| Duty bullets in source HTML | 10 | 6 | Counted direct list items in the duty section. |
| Stored task statements | 2 | 6 | Matching counts alone do not establish correct text. |
| Current task extractor on stored raw input | 2 | 6 | Reproduces the counts on the normal input. |
| Same extractor on the duty bullets joined by newlines | 10 | 6 | Section boundaries recover the missing structure. |
| Same extractor on all role lists, including qualifications | 21 | 12 | Adding newlines everywhere also counts qualifications as duties. |
| Line breaks in stored clean text → current cleaner replay | 0 → 6 | 0 → 10 | Current code recovers some field labels but still mixes sections. |

The current pattern extractor on the whole reservations page found sales and marketing. Restricting its input to the role lists removed both and yielded **zero** skills. This separates noisy input from missing vocabulary. On the Red Cross page it retained communication, procurement and logistics in both runs. Neither pattern replay repeated the old HR tag. A separate SkillNER replay on the stored text introduced unrelated browser and template terms. Treat these as review examples, not a performance comparison between models.

## How widespread is it?

The snapshot includes active, processed rows with a nonempty raw description. Counts measure stored fields. A blank requirements column does not establish that every advert has a requirements section.

| Diagnostic | Count |
| --- | ---: |
| Blank requirements across all five sources | 3,656 / 3,656 |
| Clean descriptions with no newline across all five sources | 3,656 / 3,656 |
| Blank requirements on MyJobMag | 1,011 / 1,011 |
| MyJobMag clean descriptions with no newline | 1,011 / 1,011 |
| Retained publisher warning | 1,011 / 1,011 |
| Retained CV matching promotion | 653 / 1,011 |
| Missing location link | 971 / 1,011 |
| HR tag supported by the single word “recruitment” in stored entities | 768 / 1,011 |
| No distinct stored application URL despite an application heading | 1,011 / 1,011 |
| Quality score at least 0.80 | 907 / 1,011 |

Of 847 rows containing the joined Nairobi metadata marker, 831 lacked a location link. The current location extractor returned Nairobi for **813 of those 831**. Inspect the other 18 and validate candidate changes on a copy. This is a targeted recovery check, not a measured accuracy rate. Keep existing verified links. No backfill was run.

## Where to fix it

1. **Capture the structure.** The [MyJobMag selector](../backend/app/scrapers/config.yaml) covers the printable block. The [scraper](../backend/app/scrapers/scraper.py) joins its text with an empty default separator. Capture headings, lists, publication metadata and application anchors before flattening. Keep the original evidence and preserve source offsets or an explicit mapping. Retain useful safety guidance separately from role text.
2. **Give each extractor the right input.** [Segmentation](../backend/app/normalization/text_segmentation.py) restores known field labels. [Post-processing](../backend/app/services/post_ingestion_processing_service.py) sends raw text to the task extractor and the entire cleaned block to skills and education. Neither this path nor the [scraper writer](../backend/app/scrapers/postgres_db.py) sets `requirements_raw`. Split sections first, handle alternative headings and preserve required versus preferred criteria. Leave unknown fields empty.
3. **Verify delivery.** The [detail endpoint](../backend/app/api/routes.py) returns `requirements_raw` directly. The [job page](../frontend/js/job-detail.js) hides missing requirements and splits description paragraphs on double newlines. Test headings and lists in a browser. The [application parser](../backend/app/scrapers/utils.py) requires a standalone application word in the anchor label. Both employer-labelled links use publisher-relative paths under `/apply-now/`. Verify section, destination and vacancy identity before offering Apply.
4. **Reconcile old outputs.** Repeat scrapes update `last_seen`. Processing only unprocessed rows skips existing results. The processor adds skill links and the detail route reads those links, so removing an old rule alone cannot clean the catalogue. Compare insertions, removals and protected fields in a reversible dry run. Refetch when the original DOM is essential.
5. **Measure completeness separately.** Both records scored 0.82. The [quality heuristic](../backend/app/services/processing_quality.py) awards points for a usable title, length, skill count, employer and salary. It cannot tell whether a description contains ten separate duties or whether a skill comes from a footer. Track field completeness and evidence quality by source.

## Repeat the checks

Use a read-only snapshot for the catalogue check. Record the date and revision alongside the counts. This query returns aggregates only.

```sql
SELECT source, count(*) AS processed,
       count(*) FILTER (WHERE coalesce(trim(requirements_raw), '') = '') AS blank_req,
       count(*) FILTER (WHERE strpos(description_clean, chr(10)) = 0) AS single_line,
       count(*) FILTER (WHERE location_id IS NULL) AS missing_location,
       count(*) FILTER (WHERE location_id IS NULL AND
           description_raw ILIKE '%LocationNairobiJob Field%') AS nairobi_candidates,
       count(*) FILTER (WHERE quality_score >= 0.8) AS high_score
FROM job_post
WHERE is_active AND processed_at IS NOT NULL AND length(description_raw) > 0
GROUP BY source ORDER BY processed DESC;
```

For an offline comparison, save a public source page and its matching job-detail JSON privately outside the repository. From `backend/`, use the development Python environment with `DATABASE_URL=sqlite://` and `SKILL_EXTRACTOR_MODE=patterns`. Pass the two local file paths as arguments to this snippet. Check that the first two lists are metadata and duties before interpreting the result. Other publishers and layouts need independent section identification. The snippet prints counts and skill names only.

```python
import json
import sys
from pathlib import Path

from bs4 import BeautifulSoup

from app.normalization.extractors import extract_task_statements
from app.normalization.skills import extract_skills_detailed
from app.normalization.text_segmentation import clean_description
from app.scrapers.config import get_site_cfg

page = BeautifulSoup(Path(sys.argv[1]).read_text(encoding="utf-8"), "html.parser")
job = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
cfg = get_site_cfg("myjobmag")
block = page.select_one(cfg["content_selector"])
if block is None:
    raise ValueError("Missing printable block")
groups = [
    [li.get_text(" ", strip=True) for li in ul.find_all("li", recursive=False)]
    for ul in block.select("ul")
]
if len(groups) < 3 or not groups[0] or not groups[0][0].startswith("Job Type"):
    raise ValueError("Review layout before comparison")
raw = block.get_text(separator=cfg.get("content_separator", ""), strip=True)
duties = "\n".join(groups[1])
role = "\n".join(item for group in groups[1:] for item in group)
print("List sizes", [len(group) for group in groups])
print("Stored line breaks", (job.get("description") or "").count("\n"))
print("Requirements present", bool((job.get("requirements") or "").strip()))
print("Stored skills", sorted(s["name"] for s in job.get("skills", [])))
print("Task counts, raw and duties", len(extract_task_statements(raw)),
      len(extract_task_statements(duties)))
print("Full-page skills", sorted(extract_skills_detailed(clean_description(raw) or "")))
print("Role-only skills", sorted(extract_skills_detailed(role)))
```

A matching count is only a prompt for review. Check the actual duties, evidence, preferred criteria and links before accepting a label. Record ongoing work in [PLAN.md](../PLAN.md) only.

## Replay on 28 December 2026

The EXTRACT-01 branch changes how newly ingested adverts are processed. It leaves the historical catalogue untouched. Repeated scrapes still update only the last-seen date. The scheduled processor skips processed vacancies. Neither deploying code nor rerunning the normal schedule repairs historical records.

The two linked MyJobMag pages were fetched again and processed through the scraper, database writer, post-processor and detail handler in a disposable SQLite database. Chromium rendered those responses at 390 pixels wide with requests intercepted locally. Repeating the test with role-only titles recovered both employers from the publisher's company links.

| Check | Front Office Assistant | Reservations Manager |
| --- | --- | --- |
| Duties | 10, previously 2 | 6, previously 6 |
| Criteria on the page | 3 required and 7 distinct skill bullets | 5 required and 1 preferred |
| Location and employment | Nairobi, full time | Nairobi, full time |
| Experience | 2 years | 7 years |
| Published | 26 December 2026 | 26 December 2026 |
| Visible closing date | 8 January 2027 | None shown |
| Skill examples | Reception, databases, communication | Tourplan, WETU, leadership |
| Application | Publisher route matches vacancy 1425454 | Publisher route matches vacancy 1425499 |

These are two regression cases. Final employer forms and vacancy availability still need independent checks under AUD-15. The application link has to match the sole job heading ID inside the application section on the same publisher page. A missing or ambiguous destination falls back to the listing. The reservations advert retains the alternative to Tourplan and the qualification preference. A site-wide category is insufficient evidence for a mandatory degree. The publisher's safety message is displayed separately.

### Evidence and limits

The HTML connectors retain block boundaries and inline formatting as text. The government connector also preserves extracted PDF lines and DOCX paragraph breaks. The [synthetic tests](../backend/tests/test_vacancy_details.py) cover all five source paths. Only the two MyJobMag cases above were fetched again for this change. Review more layouts before a broad release.

Section offsets in the vacancy object in job_entities refer to stored description_raw text, not HTML bytes. Masking excluded text preserves offsets for skill and experience evidence. The API exposes grouped text without internal offsets. Only recognized standalone headings start new sections. Unknown layouts can remain unstructured. The processor preserves supplied requirements and tenure. Search, matching and new embeddings include the extracted criteria. Existing vectors and historical skill links remain unchanged.

### Read-only historical triage

On 28 December the read-only scan found 3,667 active processed rows with nonempty raw text and blank requirements. Only 15, all from Runinga, contained recognizable criteria sections. The remaining 3,652 need source review before deciding which to fetch again. A missing heading does not prove the advert lacks criteria. Of 831 MyJobMag rows with the joined Nairobi marker but no location link, 813 agreed with the location extractor and 18 returned a different place. Keep the latter out of automatic location repair.

To repeat the check from the repository root, pipe JSON lines from a read-only snapshot directly to the development Python process. Use a configured read-only PostgreSQL connection. The script outputs aggregate counts and has no write mode.

```sh
set -o pipefail
PGOPTIONS="-c default_transaction_read_only=on" psql -XAt -v ON_ERROR_STOP=1 -c "
  SELECT row_to_json(v) FROM (
    SELECT source, title_raw, description_raw,
           coalesce(trim(requirements_raw), '') = '' AS missing_requirements,
           location_id IS NULL AS missing_location
    FROM job_post WHERE is_active AND processed_at IS NOT NULL
      AND length(description_raw) > 0
  ) AS v" | DATABASE_URL=sqlite:// PYTHONPATH=backend python -m app.evaluation.vacancy_coverage
```

For EXTRACT-03, review evidence on a private copy, match each URL to the same vacancy, preserve verified fields, compare skill additions and removals, regenerate impacted embeddings, and test rollback and a second run. Get owner approval before writing to production. Reprocessing alone appends skill links and cannot safely resolve stale links.

## Publisher review on 31 December 2026

Eight additional HTML pages from five ingestion paths passed isolated processing, storage, the job detail API and Chromium at 390 pixels. Each evidence span matched the saved raw text. The stored requirements matched the API response and rendered list items matched the response in order. Counts represent displayed items, including some subheadings. They are regression evidence, not precision scores.

| Source path | Catalogue ID and example | Duties | Required | Skills | Preferred |
| --- | --- | ---: | ---: | ---: | ---: |
| BrighterMonday | 99439 Lecturer | 13 | 5 | 5 | 0 |
| BrighterMonday | 99437 WASH associate | 0 | 15 | 0 | 2 |
| Government careers connector | 99459 Sidian Bank analyst | 62 | 4 | 7 | 0 |
| JobWebKenya | 99374 Accounts assistant | 17 | 13 | 0 | 0 |
| JobWebKenya | 99373 Climate specialist | 37 | 6 | 0 | 8 |
| MyJobMag | 99485 Field operator | 16 | 3 | 0 | 1 |
| Runinga | 3713 SHA roundup | 0 | 7 | 0 | 0 |
| Runinga | 3712 ADAK roundup | 0 | 7 | 0 | 1 |

The Runinga index yielded ten links after the selector update. Roundups retain shared criteria without assigning every item to each position. The government connector example is a bank careers page. It exercises HTML only. No PDF or public-service employer claim follows from that check. The tests cover repeated bullets, missing headings, optional criteria, table cells, duplicates, adverts and application form text. Private publisher HTML stays outside Git.

### Historical records and current availability

Keep vacancies, including expired adverts, in the catalogue for model training and labour-market analysis. PostgreSQL ingestion records the first explicit MyJobMag expiry notice and its UTC observation time separately from the vacancy text. A repeat visit can add evidence and update last seen. It does not replace the original advert, rewrite publisher dates or change the active flag. An observation time is not a closing date. A missing banner never automatically reopens a vacancy.

Current search, alert matching, graduate programmes, guided search and personalized recommendations omit confirmed closures. Direct detail links still show the advert with an expiry message and no application action or JobPosting markup. Historical reporting retains those records. No age cutoff, historical rewrite or production backfill is part of this change. Unobserved records may still be closed. The [guest review](guest-search.md#catalogue-review-on-31-december-2026) records the baseline.

In a separate SQLite replay, the 49 distinct guest records retained identical original descriptions and active flags after two passes. The 48 publisher notices produced stable observation times. Only the unresolved directory record remained eligible in that isolated set. This does not predict which jobs will replace those slots in production.

## Role sections and historical skill links on 1 January 2027

The [SQLite regression cases](../backend/tests/test_vacancy_details.py) use three synthetic layouts. They cover inline labels, a company profile followed by duties and requirements for appointment, and a named employer paragraph after the qualifications. Before the fix all three added marketing to the current extraction. Two also added sales.

The test first processes a vacancy that genuinely requires marketing and sales. It then replaces the description with one requiring Excel and listing SQL, runs processing twice and compares three outputs.

- The fresh `JobEntities.skills` should contain Excel and SQL with evidence in the replacement text. It should exclude the old marketing and sales tags.
- The detail API reads accumulated `JobSkill` links. Reprocessing preserves the two old links.
- The quality audit should flag both stale links as `publisher_copy_skill` and leave the supported skills alone.

For EXTRACT-03, compare stored links with fresh evidence before proposing removals. A repeat pass alone cannot clear old API tags. These synthetic cases do not measure stale link prevalence in the catalogue. Verify matched publisher records on a private copy before rollout.

## Multiple headings on one line on 2 January 2027

Two more synthetic layouts put company, role and application sections on one line. At `c63e571` both included marketing and sales alongside Excel and SQL in fresh extraction. The audit also skipped later headings after an opening “About us” label.

Ingestion now recognizes a known heading followed by a colon and content after sentence punctuation and whitespace. It replaces one separator character in a working copy so evidence offsets still refer to the original description. The audit continues scanning after an employer introduction. Both parsers accept curly apostrophes and ampersands in headings.

The same two-pass SQLite checks cover all five layouts. The separate offset test checks duties, requirements and preferences, and keeps “Document requirements: SQL” intact as prose. A local sweep checked placement and offsets for 85 heading forms. These checks cover explicit labels. They leave historical links for EXTRACT-03.

## Matched publisher replay on 2 January 2027

At `91dedb3`, all eight [December examples](#publisher-review-on-31-december-2026) returned HTTP 200 at the URLs from `/api/jobs/{id}`. The final URLs matched and the normalized page titles contained the catalogue titles. This checks vacancy identity without establishing that applications remain open. The government connector example is a bank, leaving public-service vacancies and PDFs untested.

For each page, use the source spider or government HTML parser. In two isolated SQLite databases, load the resulting description with the public ID, title, source, URL and application URL. Seed one database with the API skill names and confidence values. Leave the other without skills. Run `process_job_posts(only_unprocessed=False)` twice in pattern mode and compare `JobEntities.skills`, `job_detail` and `audit_database(include_jobs=True)` after each pass. The copies cover these fields only. They cannot establish verification history or reproduce every metadata warning.

| Catalogue ID | Source | Public links | Fresh links | Only in public data | Only in fresh extraction | Skill flags after seeding |
| --- | --- | ---: | ---: | --- | --- | --- |
| 3712 | Runinga | 2 | 2 | HR | leadership | HR, leadership |
| 3713 | Runinga | 3 | 2 | HR, teaching | leadership | HR |
| 99373 | JobWebKenya | 7 | 7 | — | — | — |
| 99374 | JobWebKenya | 6 | 4 | accounting, logistics | — | accounting, logistics |
| 99437 | BrighterMonday | 1 | 1 | customer service | databases | customer service |
| 99439 | BrighterMonday | 3 | 2 | customer service | — | customer service |
| 99459 | Government connector | 6 | 8 | — | leadership, SQL | — |
| 99485 | MyJobMag | 1 | 1 | — | — | — |

The 29 public links and 27 fresh links overlap on 22 job and skill pairs. The seeded API retained all 34 distinct pairs on both passes. Fresh skill evidence matched the source offsets. All eight sets of section counts matched December and the detail handler returned stored requirements. A second independent run on the saved inputs reproduced section counts, skill names, skill flags and audit check names. The audit reported lost bullet markers in cleaned text on all eight rows even though the API retained structured sections.

### Cases to resolve before reconciliation

The audit flagged six of the seven public-only links. The seventh, teaching on 3713, was supported by an application request for a curriculum vitae. The audit also classified leadership on 3712 as site copy even though the advert describes a leadership duty. Both Runinga pages cover multiple positions, so avoid assigning one duty to every position.

Three links survived both fresh extraction and the audit with misleading evidence. Food security on 99373 and physical security seals on 99374 produced cybersecurity. The anti-money-laundering abbreviation ML/TF on 99459 produced machine learning. A correct text offset alone cannot validate the meaning.

Keep EXTRACT-04 and EXTRACT-05 in Verify. Cover these contexts with synthetic regression cases and compare the two section parsers before EXTRACT-03. Review the seven differences individually against original records and preserve verified links. Neither a missing fresh match nor a warning alone authorizes deletion. No production write or historical removal was attempted.

## Skill context corrections on 2 January 2027

Repeated the [matched publisher replay](#matched-publisher-replay-on-2-january-2027) on the same eight saved pages and public skill snapshots. The pattern extractor now skips curriculum in a CV request and ML in ML/TF, while still accepting later valid mentions. Cybersecurity requires an explicit term such as network security or infosec. The two parsers recognize the Runinga responsibilities heading.

| Check across eight adverts | Before | After |
| --- | ---: | ---: |
| Fresh skill links | 27 | 24 |
| Public links missing from fresh extraction | 7 | 10 |
| Those links flagged by the audit | 6 | 10 |
| Fresh links questioned by the skill audit | 1 | 0 |
| Total links served after seeding with the public data | 34 | 34 |

The three newly excluded matches are cybersecurity on 99373 and 99374 and machine learning on 99459. Teaching on 3713 was already absent from fresh extraction. The audit now flags the historical link. On 3712, seven items moved into duties and the leadership match has duty evidence. These items span multiple posts and should stay grouped at advert level.

Both passes returned identical counts, skill names and audit checks in each database. Skill offsets matched source text. The ten differences are review candidates for EXTRACT-03. The audit and ingestion share rules, so agreement cannot establish accuracy. Keep verified records intact. All eight clean-text bullet warnings remain for EXTRACT-05, along with public-service coverage.
