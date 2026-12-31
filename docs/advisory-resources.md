# Advisory resource base (ADVIS-01)

Collected career-guidance reference data for the advisory platform. The
structured data lives in the repository under
[`backend/app/advisory/data/`](../backend/app/advisory/data/) and is rebuilt
into a staging SQLite database with:

```bash
cd backend && python -m app.advisory.build_db   # writes var/advisory.sqlite3
```

Source PDFs are large and are not committed; every entry below records the
source URL so any document can be re-fetched. Counts cited are from the
2026-12-30 collection pass; `python -m app.advisory.build_db` always prints
the current ones.

## A. Government career guidelines and schemes

Collected and extracted to structured JSON (`data/extracted/`). Scanned
documents without a text layer are marked OCR; their text is committed under
`data/ocr/`.

| Document | Source URL | Status | Year |
| --- | --- | --- | --- |
| Clinical Officers career guidelines | https://health.go.ke/sites/default/files/2025-02/SP%207095%20CAREER%20GUIDELINES%20FOR%20CLINICAL%20OFFICERS.pdf | text | 2024 |
| Public universities generic career guidelines | https://maseno.ac.ke/sites/default/files/2026-10/ANNEX%20II%20-%20GENERIC%20CAREER%20GUIDELINES%20AS%20AT%2003.07.2026%281%29-1.pdf | text, 400 pp | 2026 |
| TVC career guidelines (draft) | https://nuutvc.ac.ke/public/uploads/policies/career-guidelines-draft-for-tvcs-2-compressed-20261101183312-2e75.pdf | text, draft | 2026 |
| Nursing personnel career guidelines | https://nursemidwifealliance.org/documents/career-progression-guidelines-nursing-and-midwifery.pdf | text | 2025 |
| Medical social workers scheme | http://guidelines.health.go.ke:8000/media/Revised_Scheme_of_Service_for_Medical_Social_Workers_-January_2020.pdf | text | 2020 |
| PSC career management guide | https://publicservice.go.ke/wp-content/uploads/2024/03/Draft_Guidelines_For_Career_Management_in_the_Civil_Service.pdf | text, framework guide | 2018 |
| ECDE teachers scheme (county) | https://www.maarifa.cog.go.ke/sites/default/files/2023-04/ECDE%20TEACHERS%20SCHEME%20OF%20SERVICE-%20JULY%206TH%202022.pdf | text | 2022 |
| Accountants scheme | https://narok.go.ke/wp-content/uploads/2021/01/Scheme-of-Service-for-Accountants.pdf | text (may be superseded) | 2009 |
| Directorate of Personnel Management scheme | https://narok.go.ke/wp-content/uploads/2021/01/Scheme-of-Service-for-Personnel-in-the-Directorate-of-Personnel.pdf | text (may be superseded) | 2005 |
| Clerical officers scheme | https://narok.go.ke/wp-content/uploads/2021/01/Scheme-of-Service-for-Clerical-Officers.pdf | text (may be superseded) | 2007 |
| KEPHIS career guidelines | https://dataroom.kephis.org/uploads/KEPHIS%20Career%20guideline%20and%20Staff%20Establishment%20%20Manual.pdf | text | 2021 |
| KeRRA career guidelines (inside advert) | https://kerra.go.ke/wp-content/uploads/2025/12/VACANCIES-FOR-KENYA-RURAL-ROADS-AUTHORITY-2025-DETAILED-ADVERT.pdf | text | 2024 |
| Bomet county job descriptions | https://bomet.go.ke/wp-content/uploads/2023/01/Job-Descriptions-and-Specifications-25-January-2023.pdf | text | 2023 |
| Vihiga county enforcement CPG (draft) | https://vihiga.go.ke/docs/draft-regulations/2026/VWWZS94aUNwu.pdf | text; body names Kakamega in places — verify | 2026 |
| Kabianga university scheme | https://www.kabianga.ac.ke/sites/default/files/downloads/staff%20%26%20hr/hr/Scheme%20of%20Service.pdf | text | 2025 |
| Devolution Officers career guideline | https://devolution.go.ke/sites/default/files/2025-07/CAREER%20GUIDELINE%20%28PSC%29%20APPROVED%20COPY.%20JULY%202025.pdf | OCR | 2025 |
| Technical & Support Cadres guidelines (draft) | https://mps.go.ke/sites/default/files/2026-04/DRAFT%20%20CAREER%20GUIDELINES%20-%20Stakeholders.pdf | text, 166 pp | 2026 |
| Engineering Technicians CPG | https://ketrb.go.ke/sites/default/files/Career%20Progression%20Guideline%20for%20Engineering%20Technicians_compressed.pdf | OCR, 110 pp | 2025 |
| Master plan for scarce and high-priority skills | https://mps.go.ke/sites/default/files/2025-03/Master%20plan%20for%20scarce%20and%20high%20priority%20skills%20in%20the%20Public%20Service%2C%202020.pdf | text, 95 pp | 2020 |
| National Police Service uniformed CPG | http://nationalpolice.go.ke/sites/default/files/2024-08/Career%20Guidelines%20for%20NPS_2018_0.pdf | text, 339 pp | 2016 |
| Medical Officers / Dental / Pharmacists scheme | https://www.narok.go.ke/wp-content/uploads/2021/01/Scheme-of-service-for-medical-officers-dental-officers-and-pharmacists.pdf | OCR, extracted | 2016 |
| TSC career progression guidelines (teachers) | https://educationnewshub.co.ke/wp-content/uploads/2020/01/Teachers-Career-Progression-Guidelines.pdf (mirror; also newsblaze.co.ke copy) | text, 142 pp | 2017 |
| TSC CPG proposed revision (draft) | https://educationnewshub.co.ke/wp-content/uploads/2026/06/PROPOSED-REVISED-CPG.pdf | text, draft | 2026 |
| TSC circular on the 2017 CPG | https://newsblaze.co.ke/wp-content/uploads/2018/09/Circular-On-Career-Progression-Guidelines-For-Teaching-Service-1.pdf | OCR, 6 pp | 2017 |
| National guidelines on career guidance | https://tvetcdacc.go.ke/wp-content/uploads/2025/04/National-Guidelines-on-Career-Guidance-in-Kenya.pdf | OCR | 2024 |
| Economists cadre CPG ("Career booklet") | Google Drive collection (63 MB scan) | OCR, 72 pp | 2020 |
| Cultural Officers scheme | Google Drive collection | OCR | 2011 |
| Co-operative Officers scheme | Google Drive collection | OCR | 2012 |
| Drivers scheme | Google Drive collection | OCR | 2007 |
| Community health services personnel scheme | Google Drive collection | text | 2013 |
| Community oral health officers scheme | Google Drive collection | text | 2004 |
| Clinical personnel scheme (revised) | Google Drive collection | text | 2017 |
| Clinical personnel scheme (final draft) | Google Drive collection | text | 2020 |
| Health systems managers scheme (draft) | Google Drive collection | text | 2014 |
| Nursing personnel scheme (revised) | Google Drive collection | text | 2014 |
| Finance/budget officers scheme | Google Drive collection | text; text dated April 2009 | 2009 |
| Administrative officers scheme (revised) | Google Drive collection | text | 2007 |
| Administrative officers training manual | Google Drive collection | text, exam syllabus, no ladder | 2019 |
| Economists/statisticians scheme | Google Drive collection | text | 2016 |
| County Assembly Service CPG | Google Drive collection | text | 2020 |
| KNTC staff career guidelines | Google Drive collection | text, 226 pp | 2023 |
| KNEC career guidance handbook | Google Drive collection | text | 2015 |
| KNEC career booklet | Google Drive collection | text | 2018 |
| "Unlocking Career Possibilities" student guide | Google Drive collection | text, MKU guide | n.d. |
| Public Service Superannuation Regulations | Google Drive collection | law, not career guidance; kept for reference | 2025 |

**Not retrievable from the server (hosts unreachable):** Research Scientists
career guideline (PSC, Aug 2026, sri.go.ke) and Public Works career
guidelines (2017, publicworks.go.ke). The SRC-approved final TSC CPG (after
the June 2026 draft) has not been published anywhere found. KUCCPS domains
are unreachable from the server; the degree-programme catalogue was fetched
via the mirror at
https://teachersonline.co.ke/wp-content/uploads/2026/04/DEGREE_PROGRAMMES_2025.pdf.

## B. OCR identity corrections

The Drive collection's filenames did not match contents. OCR resolved:

| OCR file (`data/ocr/`) | Actual document |
| --- | --- |
| `2011_Cultural_Officers_OCR.txt` | Revised Scheme of Service for Cultural Officers, November 2011 (19 pp) |
| `Cooperative_Officers_SCANNED.txt` | Revised Scheme of Service for Co-operative Officers, letter 10 May 2012 (21 pp) |
| `Unidentified_Scheme_SCANNED.txt` | Revised Scheme of Service for Drivers, January 2007 (14 pp) |
| `Career_Booklet_SCANNED.txt` | Career Progression Guidelines for the Economists Cadre, September 2020 (72 pp) |
| `Engineering_Technicians_2025_SCANNED.txt` | Engineering Technicians CPG, February 2025 (110 pp) |
| `Medical_Officers_Dental_Pharmacists_2016.txt` | Medical Officers/Dental Officers/Pharmacists scheme, September 2016 (34 pp) |
| `Devolution_Officers_Career_2025.txt` | Devolution Officers CPG, July 2025 (33 pp) |
| `National_Career_Guidance_2024.txt` | National Guidelines on Career Guidance in Kenya (56 pp) |
| `TSC_Circular_2017_SCANNED.txt` | TSC circular on the 2017 CPG (6 pp) |

The "MKU Career Guide" scan is a duplicate variant of the September 2016
Medical Officers/Dental/Pharmacists scheme (35 pp vs 34 pp); it is not a
separate document and is not committed.

## C. Grade and pay references

- CSG to legacy job-group mapping: several secondary sources disagree. Use
  official SRC and PSC adverts as the source of record.
- Remuneration and Benefits Regulations 2026:
  https://new.kenyalaw.org/akn/ke/act/ln/2026/106/eng@2026-06-19
- Secondary summaries (not sources of record):
  https://jobinkenya.co.ke/tools/job-group-salary-kenya and
  https://currentjobs.co.ke/articles/public-service-commission-psc-schemes-of-service-job-groups-salaries
  (the latter conflicts with primary sources on letter grades and salaries).

## D. Schooling and careers

**KEMI career guidance** (https://guidance.kemi.ac.ke) — committed under
`data/kemi/`: 3 senior-school pathways, 7 tracks with subject rules, 130
careers (58 full profiles, 72 summary-only), 24-statement RIASEC inventory.
No licence or attribution statement exists on the site; reuse confirmation
is pending (see terms review).

**KUCCPS** — the 2025/2026 degree-programme catalogue (78 pp, 986 parsed
rows with cut-offs and KCSE subject requirements) is committed under
`data/kuccps/degree_programmes_2025.json`. The KUCCPS site itself
(https://kuccps.net/career-guidance, students.kuccps.ac.ke/programmes) is
unreachable from the server.

## E. Labour market (KLMIS)

Portal: https://labourmarket.go.ke/. Committed under `data/klmis/`:

- **KeSCO taxonomy** (`kesco_taxonomy.json`, public
  `/api/v1/kesco/taxonomy/` endpoint, no key required): 9 major, 40
  sub-major, 138 minor and 439 unit groups, including 5,918 occupation
  titles.
- **Vacancy dashboard snapshots** (`api/*.json`, 12 endpoints, snapshot
  2026-12-27): 7,865 postings, 49 active counties, 0 postings in the last 30
  days, 0% KeSCO-classified.
- **Data-quality notes:** county filter has case/spelling duplicates
  ("Baringo"/"BARINGO"); job titles are not normalised ("Accountant Ii");
  Nairobi is 56% of postings.

## F. Structured role/cadre extraction

One JSON per document under `data/extracted/` (44 documents). Each carries
`doc_id`, title, issuer, year, category, page count, summary, and a `cadres`
list whose grade entries record entry requirements, experience,
professional-body registration, duties, progression, salary where stated,
and page/snippet evidence — nothing is invented; uncertain OCR spots are
flagged in `notes`. Four general guides (PSC career management guide,
National Career Guidance, KUCCPS catalogue, MKU student guide) have
`cadres: []` with structure summarised in `summary`/`notes`.

2026-12-31 build: 44 documents, 354 cadres, 1,403 grade entries. The
Medical Officers/Dental Officers/Pharmacists scheme (2016) contributes 3
cadres and 22 grades: the source establishes one Director of Medical
Services grade (Job Group U) plus seven grades each of Medical Officers,
Dental Officers and Pharmacists (M–T); only Medical Officers has the Job
Group U grade, so Dental Officers and Pharmacists end at T.

## G. Terms and reuse status

Full findings: [`terms-review-2026-12-30.md`](terms-review-2026-12-30.md).

| Source | Verdict | Note |
| --- | --- | --- |
| myjobmag.co.ke | Permitted with attribution | Confirm bulk reuse of the 95k staging rows with services@myjobmag.co.ke |
| brightermonday.co.ke | Prohibited without consent | Listings may not be republished; written consent required. 2,112 BrighterMonday rows exist in production pending an owner decision |
| guidance.kemi.ac.ke | Unclear | No licence statement; confirm via the site contact |
| labourmarket.go.ke | Unclear (low risk) | Framed as public labour-market dissemination; confirm with info@labourmarket.go.ke |

## H. Scraped postings dataset

The 586 MB Drive CSV (95,358 postings: 93,282 myjobmag.co.ke, 2,076
brightermonday.co.ke) was staged outside the repository with emails and
phone numbers redacted (36,391 email + 478 phone redactions; 94,907 unique
content rows; 45 empty). A controlled import added **95,213 new rows** to
the production `job_post` table on 2026-12-28 (100 existing URLs skipped, 45
empty rows skipped), with a pre-import dump kept outside the web root. The
scheduled pipeline has since embedded all of them and mapped 96,502 jobs
into `job_dedupe_map` (duplicates recorded `pending` for admin review).

## I. Access notes

Not reachable from this server (as of 2026-12-30): kuccps.net,
students.kuccps.ac.ke, statics.kuccps.net, sri.go.ke, publicworks.go.ke.
Other hosts needed `-k` (self-signed chains) but served valid PDFs. The
public universities guideline is about 400 pages — extract grade ladders
and entry requirements, not full text.
