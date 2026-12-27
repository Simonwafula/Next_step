"""AUD-23: the admin page renews its 30-minute access token instead of expiring.

Runs frontend/js/session.js in Node with a fake fetch and localStorage.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth_routes import router as auth_router
from app.core.config import settings
from app.db.database import get_db

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
SESSION_JS = FRONTEND / "js" / "session.js"
NODE = shutil.which("node")

HARNESS = r"""
const vm = require('vm');
const fs = require('fs');
const [src, scenario] = process.argv.slice(-2);
const items = { nextstep_auth: JSON.stringify({ access_token: 'old', refresh_token: 'r1' }) };
const storage = {
  getItem: (k) => (k in items ? items[k] : null),
  setItem: (k, v) => { items[k] = String(v); },
};
const calls = [];
const valid = new Set(['old']);
let refreshOk = scenario !== 'refresh_fails';
if (scenario !== 'fresh') valid.delete('old');
const res = (status, body) => ({ ok: status < 400, status, json: async () => body });
const fakeFetch = async (url, opts = {}) => {
  const auth = (opts.headers || {}).Authorization || null;
  calls.push({ url, auth, body: opts.body ? String(opts.body) : null });
  if (url === '/api/auth/refresh') {
    if (!refreshOk) return res(401, { detail: 'Invalid refresh token' });
    valid.add('new');
    return res(200, { access_token: 'new', refresh_token: 'r2', user: { is_admin: true } });
  }
  if (url === '/api/public') return res(401, { detail: 'nope' });
  if (auth && valid.has(auth.slice(7))) return res(200, { url });
  return res(401, { detail: 'Could not validate credentials' });
};
const ctx = { URLSearchParams, globalThis: {} };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(src, 'utf8'), ctx);
const s = ctx.NEXTSTEP_SESSION.createSession({ apiBase: '/api', fetchImpl: fakeFetch, storage });
const h = (t) => ({ headers: { Authorization: `Bearer ${t}` } });
(async () => {
  const out = { results: [], errors: [] };
  const run = async (p) => { try { out.results.push(await p); } catch (e) { out.errors.push(e.status); } };
  if (scenario === 'concurrent') {
    await Promise.all([run(s.requestJson('/api/a', h('old'))), run(s.requestJson('/api/b', h('old')))]);
    await run(s.requestJson('/api/c', h('old')));  // stale closure token
  } else if (scenario === 'public') {
    await run(s.requestJson('/api/public', {}));
  } else {
    await run(s.requestJson('/api/admin/overview', h('old')));
  }
  out.calls = calls;
  out.stored = JSON.parse(items.nextstep_auth);
  console.log(JSON.stringify(out));
})();
"""


def _run(scenario):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run(
        [NODE, "-e", HARNESS, "--", str(SESSION_JS), scenario],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return json.loads(proc.stdout)


def _refreshes(out):
    return [c for c in out["calls"] if c["url"] == "/api/auth/refresh"]


def test_expired_token_is_renewed_and_request_retried():
    out = _run("expired")
    assert out["errors"] == []
    assert out["results"] == [{"url": "/api/admin/overview"}]
    refreshes = _refreshes(out)
    assert len(refreshes) == 1
    assert refreshes[0]["body"] is None
    assert out["calls"][-1]["auth"] == "Bearer new"
    assert out["stored"]["access_token"] == "new"
    assert "refresh_token" not in out["stored"]


def test_valid_token_needs_no_refresh():
    out = _run("fresh")
    assert out["errors"] == []
    assert _refreshes(out) == []


def test_concurrent_401s_share_one_refresh_and_stale_tokens_are_replaced():
    out = _run("concurrent")
    assert out["errors"] == []
    assert len(out["results"]) == 3
    assert len(_refreshes(out)) == 1
    # The third call passed the old token but was sent with the stored new one.
    assert out["calls"][-1] == {"url": "/api/c", "auth": "Bearer new", "body": None}


def test_failed_refresh_surfaces_401_without_looping():
    out = _run("refresh_fails")
    assert out["errors"] == [401]
    assert len(_refreshes(out)) == 1
    assert len(out["calls"]) == 2
    assert out["stored"]["access_token"] == "old"


def test_unauthenticated_requests_never_refresh():
    out = _run("public")
    assert out["errors"] == [401]
    assert _refreshes(out) == []


def test_admin_page_loads_session_helper_before_admin_script():
    html = (FRONTEND / "admin.html").read_text()
    assert html.index("js/session.js") < html.index("js/admin.js")


def test_refresh_endpoint_accepts_stored_refresh_token(db_session_factory, monkeypatch):
    """The form field the helper sends works without cookies."""
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", False)
    app = FastAPI()
    app.include_router(auth_router, prefix="/api/auth")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={
                "email": "refresh.user@example.com",
                "password": "correct-horse-battery-staple",
                "full_name": "Refresh User",
            },
        )
        assert reg.status_code == 200, reg.text
        assert "refresh_token" not in reg.json()
        refresh_token = reg.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)
        assert refresh_token
        client.cookies.clear()
        resp = client.post("/api/auth/refresh", data={"refresh_token": refresh_token})
        assert resp.status_code == 200, resp.text
        new_access = resp.json()["access_token"]
        client.cookies.clear()
        me = client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {new_access}"}
        )
        assert me.status_code == 200
