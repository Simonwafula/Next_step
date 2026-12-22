"""Read-only production runtime preflight checks (PIPE-05).

The checks never modify the environment or database. They verify that the
interpreter's installed distributions match ``backend/requirements.txt`` and
that Alembic can be imported and list exactly one migration head.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Mapping

from packaging.requirements import InvalidRequirement, Requirement

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_REQUIREMENTS = BACKEND_DIR / "requirements.txt"
DEFAULT_ALEMBIC_INI = BACKEND_DIR / "alembic.ini"

_HEAD_LINE = re.compile(r"^\s*([0-9A-Za-z_]+)\s+\(head\)\s*$")


def normalize_dist_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(path: Path) -> list[Requirement]:
    """Parse requirement lines, ignoring comments and blank/option lines."""
    requirements: list[Requirement] = []
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        try:
            requirements.append(Requirement(line))
        except InvalidRequirement:
            continue
    return requirements


def _installed_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name")
        if not name:
            continue
        versions[normalize_dist_name(name)] = dist.version
    return versions


def check_requirements(
    requirements_path: Path = DEFAULT_REQUIREMENTS,
    *,
    installed: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Compare requirements.txt pins with installed distributions."""
    versions = (
        {normalize_dist_name(k): v for k, v in installed.items()}
        if installed is not None
        else _installed_versions()
    )
    problems: list[dict[str, str]] = []
    checked = 0
    requirements = parse_requirements(requirements_path)
    for req in requirements:
        checked += 1
        key = normalize_dist_name(req.name)
        actual = versions.get(key)
        if actual is None:
            problems.append(
                {
                    "name": req.name,
                    "requirement": str(req),
                    "installed": None,
                    "status": "missing",
                    "detail": f"not installed (required {req})",
                }
            )
            continue
        if req.url:
            # Direct URL installs expose a version too; presence is enough here.
            continue
        if req.specifier and not req.specifier.contains(actual, prereleases=True):
            problems.append(
                {
                    "name": req.name,
                    "requirement": str(req),
                    "installed": actual,
                    "status": "drift",
                    "detail": f"installed {actual}, required {req.specifier}",
                }
            )
    return {
        "path": str(requirements_path),
        "checked": checked,
        "ok": not problems,
        "problems": problems,
    }


def _default_run_command(command: list[str], cwd: Path) -> tuple[int, str, str]:
    completed = subprocess.run(
        command,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return completed.returncode, completed.stdout, completed.stderr


def check_alembic(
    alembic_ini_path: Path = DEFAULT_ALEMBIC_INI,
    *,
    available: bool | None = None,
    import_error: str | None = None,
    run_command: Callable[[list[str], Path], tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """Verify Alembic is importable and can list a single migration head."""
    ini_path = Path(alembic_ini_path).resolve()
    migration_command = [
        sys.executable,
        "-m",
        "alembic",
        "-c",
        str(ini_path),
        "upgrade",
        "heads",
    ]
    base = {
        "alembic_ini": str(ini_path),
        "migration_command": migration_command,
        "import_ok": False,
        "heads": [],
        "single_head": False,
        "status": "error",
        "detail": "",
    }
    if available is None:
        try:
            importlib.import_module("alembic")
            available = True
        except Exception as exc:  # pragma: no cover - depends on runtime env
            available = False
            import_error = import_error or f"{type(exc).__name__}: {exc}"
    if not available:
        return {
            **base,
            "status": "missing",
            "detail": import_error
            or "alembic is not importable in this interpreter; install it with "
            "owner approval (it is listed in backend/requirements.txt)",
        }

    base["import_ok"] = True
    runner = run_command or _default_run_command
    try:
        code, stdout, stderr = runner(
            [sys.executable, "-m", "alembic", "-c", str(ini_path), "heads"],
            ini_path.parent,
        )
    except Exception as exc:
        return {
            **base,
            "status": "error",
            "detail": f"{type(exc).__name__}: {exc}",
        }

    heads = [
        match.group(1)
        for line in (stdout or "").splitlines()
        if (match := _HEAD_LINE.match(line))
    ]
    if code != 0:
        detail = (stderr or stdout or "").strip().splitlines()
        return {
            **base,
            "status": "error",
            "detail": detail[-1] if detail else f"alembic exited {code}",
        }
    if not heads:
        nonempty = [
            line.strip() for line in (stdout or "").splitlines() if line.strip()
        ]
        heads = [line.split()[0] for line in nonempty]
    if len(heads) == 1:
        return {
            **base,
            "heads": heads,
            "single_head": True,
            "status": "ok",
            "detail": f"single Alembic head {heads[0]}",
        }
    return {
        **base,
        "heads": heads,
        "status": "multiple_heads" if len(heads) > 1 else "error",
        "detail": (
            f"{len(heads)} Alembic heads reported: {', '.join(heads)}"
            if heads
            else "alembic heads reported no revisions"
        ),
    }


def run_runtime_checks(
    requirements_path: Path = DEFAULT_REQUIREMENTS,
    alembic_ini_path: Path = DEFAULT_ALEMBIC_INI,
    *,
    installed: Mapping[str, str] | None = None,
    alembic_available: bool | None = None,
    run_command: Callable[[list[str], Path], tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    requirements = check_requirements(requirements_path, installed=installed)
    alembic = check_alembic(
        alembic_ini_path,
        available=alembic_available,
        run_command=run_command,
    )
    ok = requirements["ok"] and alembic["status"] == "ok"
    return {
        "ok": ok,
        "python": sys.executable,
        "requirements": requirements,
        "alembic": alembic,
    }


def report_as_json(report: Mapping[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True)
