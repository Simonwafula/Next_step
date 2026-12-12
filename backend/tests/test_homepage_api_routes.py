"""AUD-14: every API path the homepage scripts call is a registered route.

The homepage requested a nonexistent /api/trending on every load.  Its
trending display is the market-pulse panel (/api/analytics/market-pulse).
"""

import re
from pathlib import Path

from app import main as main_module

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
API_PATH = re.compile(r"\$\{apiBase\}(/[A-Za-z0-9/_-]*)")
SCRIPT_SRC = re.compile(r'<script\s+src="(js/[^"]+)"')


def _homepage_paths() -> set[str]:
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    scripts = SCRIPT_SRC.findall(html)
    assert "js/main.js" in scripts
    paths = set()
    for src in scripts:
        paths.update(API_PATH.findall((FRONTEND / src).read_text(encoding="utf-8")))
    return paths


def _route_patterns() -> list[re.Pattern]:
    # The OpenAPI schema lists every routed path in both the pinned and the
    # newer runtime FastAPI (which no longer flattens app.routes).
    patterns = []
    for path in main_module.app.openapi()["paths"]:
        if not path.startswith("/api/"):
            continue
        regex = re.sub(r"\{[^}]+\}", "[^/]+", path.rstrip("/"))
        patterns.append(re.compile(regex + "/?"))
    return patterns


def _registered(path: str, patterns: list[re.Pattern]) -> bool:
    full = "/api" + path
    # A trailing slash means an id or segment is appended at runtime.
    candidates = [full + "x"] if full.endswith("/") else [full]
    return any(p.fullmatch(c) for p in patterns for c in candidates)


def test_homepage_scripts_reference_only_registered_routes():
    patterns = _route_patterns()
    paths = _homepage_paths()
    assert "/analytics/market-pulse" in paths
    missing = sorted(p for p in paths if not _registered(p, patterns))
    assert missing == []


def test_homepage_no_longer_requests_trending():
    assert "/trending" not in _homepage_paths()
