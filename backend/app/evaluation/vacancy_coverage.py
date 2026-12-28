"""Count replay candidates from streamed JSON rows without changing the catalogue."""

import json
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable

from ..normalization.entities import extract_location_detailed
from ..normalization.vacancy import split_vacancy


def coverage(rows: Iterable[dict]) -> dict[str, dict[str, int]]:
    counts = defaultdict(Counter)
    for row in rows:
        source = row["source"]
        totals = counts[source]
        raw = row["description_raw"] or ""
        totals["processed"] += 1
        if row["missing_requirements"]:
            totals["blank_requirements"] += 1
            candidate = split_vacancy(raw)
            if candidate and candidate.requirements():
                totals["review_sections"] += 1
            else:
                totals["no_recoverable_criteria"] += 1
        if (
            row["missing_location"]
            and "myjobmag" in source
            and "locationnairobijob field" in raw.casefold()
        ):
            location = extract_location_detailed(row["title_raw"], raw)
            if location and location["value"] == "Nairobi":
                totals["review_nairobi"] += 1
            else:
                totals["location_conflict_or_unknown"] += 1
    return {key: dict(value) for key, value in counts.items()}


if __name__ == "__main__":
    print(json.dumps(coverage(json.loads(line) for line in sys.stdin), sort_keys=True))
