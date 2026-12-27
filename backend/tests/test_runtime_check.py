"""PIPE-05 runtime dependency and Alembic preflight checks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from app.services import runtime_check as rc

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


def _fake_runner(stdout: str, code: int = 0, stderr: str = ""):
    calls = []

    def run(command, cwd):
        calls.append((command, cwd))
        return code, stdout, stderr

    run.calls = calls  # type: ignore[attr-defined]
    return run


def test_requirements_check_reports_ok_missing_and_drift(tmp_path):
    reqs = tmp_path / "requirements.txt"
    reqs.write_text(
        "\n".join(
            [
                "# comment",
                "present==1.0",
                "range>=2.0,<3.0",
                "drifted==1.2.3",
                "missing==0.1",
                "direct @ https://example.test/pkg.whl",
            ]
        ),
        encoding="utf-8",
    )
    report = rc.check_requirements(
        reqs,
        installed={
            "present": "1.0",
            "range": "2.5",
            "drifted": "9.9",
            "direct": "3.0",
        },
    )
    assert report["checked"] == 5
    assert report["ok"] is False
    by_name = {p["name"]: p for p in report["problems"]}
    assert set(by_name) == {"drifted", "missing"}
    assert by_name["drifted"]["status"] == "drift"
    assert by_name["drifted"]["installed"] == "9.9"
    assert by_name["missing"]["status"] == "missing"


def test_repo_requirements_split_runtime_dev_optional():
    runtime = {
        rc.normalize_dist_name(req.name)
        for req in rc.parse_requirements(BACKEND_DIR / "requirements.txt")
    }
    dev = {
        rc.normalize_dist_name(req.name)
        for req in rc.parse_requirements(BACKEND_DIR / "requirements-dev.txt")
    }
    optional_path = BACKEND_DIR / "requirements-optional.txt"
    optional = {
        rc.normalize_dist_name(req.name) for req in rc.parse_requirements(optional_path)
    }
    assert "alembic" in runtime
    assert "requests" in runtime and "ratelimit" in runtime
    assert "pytest" not in runtime and "pytest-asyncio" not in runtime
    assert {"ruff", "pytest", "pytest-asyncio"} <= dev
    assert {"matplotlib", "wordcloud", "fastapi-mail"} <= optional


def test_alembic_check_missing_without_module():
    report = rc.check_alembic(available=False, import_error="ModuleNotFoundError")
    assert report["status"] == "missing"
    assert report["import_ok"] is False
    assert report["single_head"] is False
    assert "upgrade heads" in " ".join(report["migration_command"])


def test_alembic_check_single_and_multiple_heads(tmp_path):
    ini = tmp_path / "alembic.ini"
    ini.write_text("[alembic]\n", encoding="utf-8")

    ok_runner = _fake_runner("abc123 (head)\n")
    report = rc.check_alembic(ini, available=True, run_command=ok_runner)
    assert report["status"] == "ok"
    assert report["single_head"] is True
    assert report["heads"] == ["abc123"]
    assert ok_runner.calls[0][1] == tmp_path

    multi = rc.check_alembic(
        ini,
        available=True,
        run_command=_fake_runner("abc123 (head)\ndef456 (head)\n"),
    )
    assert multi["status"] == "multiple_heads"
    assert multi["heads"] == ["abc123", "def456"]

    broken = rc.check_alembic(
        ini,
        available=True,
        run_command=_fake_runner("", code=2, stderr="boom\nlast line\n"),
    )
    assert broken["status"] == "error"
    assert "last line" in broken["detail"]


def test_actual_alembic_cli_reports_one_head_and_script_json(
    expected_alembic_head, capsys, monkeypatch
):
    pytest.importorskip("alembic")
    report = rc.check_alembic()
    assert report["status"] == "ok", report
    assert report["import_ok"] is True
    assert report["single_head"] is True
    assert report["heads"] == [expected_alembic_head]

    # The CLI script exits cleanly when runtime dependencies and Alembic pass.
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_runtime

    def fake_checks(requirements_path, alembic_ini_path):
        return {
            "ok": True,
            "python": sys.executable,
            "requirements": {
                "path": str(requirements_path),
                "checked": 1,
                "ok": True,
                "problems": [],
            },
            "alembic": report,
        }

    monkeypatch.setattr(check_runtime, "run_runtime_checks", fake_checks)
    assert check_runtime.main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["alembic"]["heads"] == [expected_alembic_head]


def test_run_runtime_checks_combines_requirements_and_alembic(tmp_path):
    reqs = tmp_path / "requirements.txt"
    reqs.write_text("demo==1.0\n", encoding="utf-8")
    ini = tmp_path / "alembic.ini"
    ini.write_text("[alembic]\n", encoding="utf-8")
    report = rc.run_runtime_checks(
        reqs,
        ini,
        installed={"demo": "1.0"},
        alembic_available=True,
        run_command=_fake_runner("abc123 (head)\n"),
    )
    assert report["ok"] is True
    assert report["requirements"]["ok"] is True
    assert report["alembic"]["single_head"] is True

    failed = rc.run_runtime_checks(
        reqs,
        ini,
        installed={},
        alembic_available=False,
    )
    assert failed["ok"] is False
    assert failed["requirements"]["problems"][0]["status"] == "missing"
    assert failed["alembic"]["status"] == "missing"
