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
