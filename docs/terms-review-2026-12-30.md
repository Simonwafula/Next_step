# Terms-of-use review for four data sources (NextStep)

Research date: 2026-12-30. Read-only research; no repo or production changes.
Question for each source: may NextStep (nextstep.co.ke, public Kenyan job-advice
platform) reuse/redistribute the data we already hold?

---

## 1. myjobmag.co.ke — 95k scraped job rows

**Terms page:** https://www.myjobmag.co.ke/terms (revised 01/06/2012 — old and brief)
**Privacy policy:** https://www.myjobmag.co.ke/privacy
**robots.txt:** https://www.myjobmag.co.ke/robots.txt
**Official syndication pages:** https://www.myjobmag.co.ke/feeds/ (multiple RSS/XML
feeds) and Job Widget at /widget/feed-widget — both linked in the site footer
under "Sharing".

**robots.txt (relevant parts):** listing pages are NOT disallowed. Only
`/search/jobs?*`, `/*?`, profiles, auth pages, `/apply-now/`, `/job-application/`
and `/learn/` are disallowed. Job listing pages and category pages are crawlable.

**Relevant clauses (quotes):**
> "You have the right to redistribute the service (alerts) we send to you."

> "We do not delete job postings placed on the website after expiry. We only
> disable the application process."

There is no anti-scraping, anti-redistribution, or IP-ownership clause anywhere
in the terms. The terms concern the alert service, liability, and service
termination.

**Positive signals for reuse:**
- Explicit redistribution right granted for the alert service.
- MyJobMag operates public syndication products (RSS/XML feeds, job widget,
  HTML sitemap) specifically for others to republish listings — redistribution
  is part of their intended use.
- robots.txt permits crawling of job and category listing pages.

**Caveats:**
- The terms are dated 01/06/2012 and never explicitly address scraping the site
  or redistributing the listing database itself; the explicit grant covers
  "alerts".
- We scraped rather than using their XML feed; the feeds page does not state a
  licence over feed contents.

**Verdict: PERMITTED (conditional).** Redistribution is explicitly granted for
the alert service and clearly intended (they ship RSS/XML feeds and a widget
for republishing), and no clause prohibits reuse. For the 95k-row bulk dataset,
keep visible attribution ("Source: MyJobMag Kenya") with links to the source
listing, prefer/credit the official feed as the distribution channel, and send
a short confirmation email to services@myjobmag.co.ke covering bulk database
reuse. Low legal risk overall; it is a free-information aggregator.

---

## 2. brightermonday.co.ke — 2k rows + legacy scrape

**Terms page:** https://www.brightermonday.co.ke/terms-of-use (site footer links
`/terms` to the same page; Kenya-law governed, BrighterMonday Limited /
Cheki Africa Media / affiliates incl. kazi.co.ke and jobberman.com).
**robots.txt:** https://www.brightermonday.co.ke/robots.txt

**robots.txt (relevant part):** `Disallow: /job/` — **individual job pages are
disallowed to all crawlers**, alongside `/api/`, `/blog`, account pages, and
all filtered listing URLs (`?keywords=`, `?page=` beyond 2–10, etc.).

**Relevant clauses (quotes):**
> "Information for personal, non-commercial use only — You agree that
> information contained on this Site is for personal use only and may not be
> sold, redistributed or used for any commercial purpose."

> "You may not modify, copy, reproduce, republish, upload, post, transmit or
> distribute in any way any material from this or any other version of the Site
> including but not limited to ... job content ... advertiser identities ..."

> "You may not use data mining, robots, screen scraping, or similar data
> gathering and extraction tools on this Site for establishing, maintaining,
> advancing or reproducing information contained on our Site on your own
> website or in any other publication, except with our prior written consent."

> "Copyright in the material and trademarks on this Site are owned by
> BrighterMonday.com ..."

**Verdict: PROHIBITED (unless written consent is obtained).** The terms
explicitly forbid scraping and redistribution of job content for commercial or
publication purposes, robots.txt disallows `/job/` pages, and copyright is
asserted. A consent route exists ("except with our prior written consent"), so
if the data is needed, contact BrighterMonday Kenya (via the Help centre /
contact-us page) for a written licence or data partnership. Until then: do not
republish the 2k rows (or legacy scrape) on NextStep public pages; internal
aggregate/statistical analysis from them is the only defensible use, and even
that is beyond what the terms grant.

---

## 3. guidance.kemi.ac.ke — KEMI career-guidance content (130 careers, pathways, interest inventory)

**Site:** https://guidance.kemi.ac.ke — Laravel + Inertia SPA ("Career Guidance
Training System", a Kenya Education Management Institute (KEMI) initiative;
footer tagline: "A Ministry of Education State Corporation").
**Terms page:** https://guidance.kemi.ac.ke/terms (client-rendered; static
strings live in the inlined i18n payload of the homepage — extracted below).
**Related pages:** /about, /faq, /contact, /privacy. robots.txt allows
everything (`Disallow:` empty).

**All substantive terms clauses (complete, from the site's own i18n strings):**
> "Terms of use — The basic rules for using the Career Guidance Training
> System."

> "Using the system: The system is provided by KEMI to help learners explore
> Senior School pathways and careers. Use it for its intended educational
> purpose and provide accurate information when you register."

> "Your account: Keep your login details private. ... Teacher and administrator
> accounts carry access to learner data and must be used responsibly and only
> for guidance."

> "Guidance, not a guarantee: Recommendations are a starting point for a
> conversation with a career teacher, not a final decision or a guarantee of
> any outcome."

> About page: "Open access — Learners, parents and teachers can explore
> pathways and careers without an account."

> Footer: "All rights reserved."

**Findings:** There is NO licence statement (no Creative Commons or open-data
licence), NO copyright/attribution statement beyond "All rights reserved", and
NO clause about scraping, redistribution, or reuse of the careers/pathways
content. The site positions itself as public, open-access, educational
government (MoE State Corporation) content, and its robots.txt is fully open,
but nothing explicitly grants reuse.

**Verdict: UNCLEAR.** Nothing prohibits reuse and the site is public,
open-access, government-owned educational content, but there is also no licence
granting republication — "All rights reserved" is asserted. Confirm with KEMI
(contact form at https://guidance.kemi.ac.ke/contact; KEMI is reachable as a
Ministry of Education State Corporation) whether the 130-career database,
pathways and interest-inventory items may be reused with attribution on
NextStep. Ask for written permission or a stated licence; keep attribution
("Source: KEMI Career Guidance, Ministry of Education") meanwhile and avoid
reproducing their assessment instruments verbatim.

---

## 4. labourmarket.go.ke — KLMIS vacancy dashboard + KeSCO taxonomy

**Terms page:** https://labourmarket.go.ke/terms/ — Terms of Use, **Effective
13 Feb 2026**, State Department for Labour and Skills Development, Ministry of
Labour and Social Protection, Republic of Kenya.
**Disclaimer page:** https://labourmarket.go.ke/disclaimer/ — Disclaimer
Notice, Effective 13 Feb 2026.
**robots.txt:** none (404) — no crawl restrictions declared.

**Relevant clauses (quotes):**

Terms, General Terms of Use:
> "The information, linkages, and services provided on this portal are meant
> for employers, job seekers, researchers, investors, and stakeholders in the
> labour market and are subject to the terms and conditions set out below."

> "This site is accessible to the public. Users should however be aware that
> while on this website they are subject to the monitoring of their visits, and
> all the applicable laws and regulations governing hacking, modifying the
> content, or posting of information that may violate the copyright laws of the
> Republic of Kenya or as otherwise applicable."

Disclaimer:
> "The information on this website is presented ... for the purpose of
> disseminating labour market information to the public."

Footer: "Free Open Access" badge, alongside "© 2026 KLMIS · All Rights
Reserved". Contact: info@labourmarket.go.ke, +254 (020) 2729801 / 804–819.

**Findings (recheck 2026-12-30):** The terms remain silent on reuse,
redistribution, statistics, and data licensing — they cover user conduct
(hacking, content modification, copyright violations under Kenyan law), job
seeker/employer registration, and liability. The disclaimer expressly frames
the content as public dissemination. No open-data licence (e.g. CC BY) is
stated anywhere; copyright is reserved. KeSCO (Kenya Standard Classification of
Occupations) is a national statistical classification published here, similar
in role to ISCO; official national classifications are customarily reusable,
but that custom is not stated on this site.

**Verdict: UNCLEAR (recheck confirms the previous review).** The 13 Feb 2026
terms still say nothing explicit about reusing statistics or the vacancy data;
the site simultaneously claims "All Rights Reserved" and advertises "Free Open
Access" with a public-dissemination purpose. Risk is low for aggregate
statistics and KeSCO codes (Government of Kenya content disseminated to the
public), but a formal grant is missing. Confirm data-reuse/attribution terms
with the State Department for Labour and Skills Development at
info@labourmarket.go.ke (+254 (020) 2729801) — one email covering vacancy
statistics and the KeSCO taxonomy; request an explicit licence or a simple
written OK for republication with attribution.

---

## Summary

| Source | Terms URL | Key clause | Verdict |
|---|---|---|---|
| myjobmag.co.ke | myjobmag.co.ke/terms (2012) | "You have the right to redistribute the service (alerts) we send to you"; no anti-scraping clause; public RSS/XML feeds + widget | **PERMITTED** (conditional: attribution, prefer official feed, confirm bulk reuse with services@myjobmag.co.ke) |
| brightermonday.co.ke | brightermonday.co.ke/terms-of-use | "personal use only and may not be sold, redistributed or used for any commercial purpose"; "may not use data mining, robots, screen scraping ... except with our prior written consent"; robots.txt disallows `/job/` | **PROHIBITED** (without prior written consent from BrighterMonday Kenya) |
| guidance.kemi.ac.ke | guidance.kemi.ac.ke/terms (i18n payload; page is client-rendered) | Only "Use it for its intended educational purpose"; "Open access"; footer "All rights reserved"; no licence or reuse clause at all | **UNCLEAR** (confirm with KEMI /contact — MoE State Corporation; attribution meanwhile, don't copy assessment instruments verbatim) |
| labourmarket.go.ke | labourmarket.go.ke/terms/ + /disclaimer/ (both effective 13 Feb 2026) | Silent on data reuse; disclaimer: content presented "for the purpose of disseminating labour market information to the public"; "All Rights Reserved" + "Free Open Access" | **UNCLEAR** (low risk for stats/KeSCO; confirm licence with info@labourmarket.go.ke) |

**Immediate practical guidance for NextStep:**
1. Do not publish BrighterMonday-derived listings publicly — this is the one
   clear prohibition. Either obtain written consent or drop the 2k rows
   (legacy scrape included) from anything user-facing.
2. MyJobMag rows are the lowest-risk of the two job boards; attribute and
   confirm bulk use by email.
3. KEMI and KLMIS are both government content with public-service framing but
   no explicit licence; a single written confirmation each (KEMI contact form;
   info@labourmarket.go.ke) would move both to PERMITTED-with-attribution.
   KeSCO codes specifically are a national classification — strong argument
   for reuse, still worth the same email.
4. Preserve evidence spans and source URLs per row regardless of source, so
   attribution and takedown are possible per listing.
