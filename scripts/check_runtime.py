#!/usr/bin/env python3
"""Read-only preflight for runtime dependencies and Alembic availability.

Run with the production interpreter:
    /home/nextstep.co.ke/.venv/bin/python scripts/check_runtime.py

Installing missing packages or changing the runtime venv requires owner
approval. This script only reports what is present and runs ``alembic heads``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.runtime_check import (  # noqa: E402
    DEFAULT_ALEMBIC_INI,
    DEFAULT_REQUIREMENTS,
    report_as_json,
    run_runtime_checks,
)


def _print_human(report: dict) -> None:
    status = "PASS" if report["ok"] else "FAIL"
    print(f"Runtime check: {status}")
    print(f"Python: {report['python']}")

    req = report["requirements"]
    req_status = "PASS" if req["ok"] else "FAIL"
    print(f"Requirements ({req['path']}): {req_status} ({req['checked']} checked)")
    for problem in req["problems"]:
        print(f"  - {problem['name']}: {problem['status']}: {problem['detail']}")

    alembic = report["alembic"]
    print(f"Alembic: {alembic['status']} ({alembic['detail']})")
    if alembic["heads"]:
        print(f"  heads: {', '.join(alembic['heads'])}")
    print(f"  migrate: {' '.join(alembic['migration_command'])}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )
    parser.add_argument(
        "--requirements",
        default=str(DEFAULT_REQUIREMENTS),
        help="Path to requirements.txt",
    )
    parser.add_argument(
        "--alembic-ini",
        default=str(DEFAULT_ALEMBIC_INI),
        help="Path to backend/alembic.ini",
    )
    args = parser.parse_args(argv)
    report = run_runtime_checks(
        Path(args.requirements),
        Path(args.alembic_ini),
    )
    if args.json:
        print(report_as_json(report))
    else:
        _print_human(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
