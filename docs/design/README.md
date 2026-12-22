# NextStep workspace design review

**DES-26 · Concept for review · 22 December 2026**

[Open the standalone prototype source](nextstep-workspace.html) and choose **Download raw file**, then open the downloaded file in a browser. It works offline. The prototype contains 84 synthetic vacancies. All changes are simulated in memory. Reloading the downloaded file starts a fresh session.

## Overview and review inbox

Start with **Review missing companies**. The review inbox counts missing fields. An advert with two missing fields contributes two issues. Each bar in New vacancies opens that day’s records.

![Desktop overview with catalogue counts, collection activity and review queues](overview.png)

## See evidence and correct one record

Filter the missing-company list to Career Post and open **Accountant II – Nairobi**. Compare the advert, cleaned title and mapped occupation before linking the vacancy to **Kijani Ledger**. Give a reason, preview the change and confirm. The item leaves the filtered queue. Use Undo to restore it. Try **Unmapped title** for the equivalent mapping flow.

![Original advert beside the editable record with Back and All vacancies controls](vacancy.png)

## Company directory

Open **Companies**, inspect a company and choose **View all** to browse its postings. Back returns to the profile. All vacancies opens the entire collection. Company edits display the number of linked postings affected.

![Company detail with hiring breakdown and linked vacancies](company.png)

## Mobile confirmation

On phones the advert appears first, followed by the record fields. The menu also gives access to the seeker view. The confirmation screen shows the scope and the effect on the queue.

<img src="preview-mobile.png" width="390" alt="Mobile preview showing the employer change and the count dropping from twelve to eleven">

## Additional paths

- Open **Sources**, inspect a site and browse its vacancies. Creating a source produces a draft. It cannot contact a site.
- Use **Labour market** to move from an occupation count to its evidence.
- Switch to **Read-only view** to see how controls change. This simulates presentation only. Production access still needs server-side enforcement.
- Open **Seeker view**, inspect evidence for a match and save a vacancy. The sample uses Excel as the seeker’s skill.
- **Reset sample** clears the walkthrough. Change history supports undo in reverse order.

## Decisions for review

1. Should the first page lead with hiring demand or outstanding corrections?
2. Can reviewers tell the difference between changing one vacancy and changing a shared company?
3. Is the evidence visible soon enough on a phone?

[Planning brief](../plans/2026-12-22-management-and-seeker-navigation.md). Live writes, staff permissions, source activation, multi-user conflicts, durable history, production counts and the rest of the seeker dashboard remain outside this design review.
