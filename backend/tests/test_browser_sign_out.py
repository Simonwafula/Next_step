"""AUD-10: browser sign-out clears the server session, not just local storage."""

import json
import re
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
NODE = shutil.which("node")

HARNESS = r"""
const vm = require('vm');
const fs = require('fs');
const [src, scenario] = process.argv.slice(-2);
const items = { nextstep_auth: JSON.stringify({ access_token: 'a1', refresh_token: 'r1' }) };
const storage = {
  getItem: (k) => (k in items ? items[k] : null),
  setItem: (k, v) => { items[k] = String(v); },
  removeItem: (k) => { delete items[k]; },
};
const calls = [];
const fakeFetch = async (url, opts = {}) => {
  calls.push({ url, method: opts.method, credentials: opts.credentials,
               auth: (opts.headers || {}).Authorization || null });
  if (scenario === 'offline') throw new TypeError('Failed to fetch');
  const status = scenario === 'server_error' ? 500 : 200;
  return { ok: status < 400, status, json: async () => ({}) };
};
const ctx = { URLSearchParams, globalThis: {} };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(src, 'utf8'), ctx);
const s = ctx.NEXTSTEP_SESSION.createSession({ apiBase: '/api', fetchImpl: fakeFetch, storage });
s.signOut().then((result) => {
  console.log(JSON.stringify({ result, calls, stored: items.nextstep_auth || null }));
});
"""


def _run(scenario):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run(
        [NODE, "-e", HARNESS, "--", str(FRONTEND / "js" / "session.js"), scenario],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return json.loads(proc.stdout)


def test_sign_out_calls_backend_and_clears_local_session():
    out = _run("ok")
    assert out["result"] == {"ok": True}
    assert out["calls"] == [
        {
            "url": "/api/auth/logout",
            "method": "POST",
            "credentials": "same-origin",
            "auth": "Bearer a1",
        }
    ]
    assert out["stored"] is None


@pytest.mark.parametrize("scenario", ["offline", "server_error"])
def test_failed_sign_out_is_reported_and_session_kept(scenario):
    out = _run(scenario)
    assert out["result"]["ok"] is False
    assert "still signed in" in out["result"]["message"]
    assert out["stored"] is not None


@pytest.mark.parametrize(
    ("page", "script", "button"),
    [
        ("index.html", "main.js", "logoutBtn"),
        ("dashboard.html", "dashboard-ui.js", "dashboardSignOut"),
        ("admin.html", "admin.js", "adminSignOut"),
    ],
)
def test_every_sign_out_button_uses_backend_logout(page, script, button):
    html = (FRONTEND / page).read_text()
    assert html.index("js/session.js") < html.index(f"js/{script}")
    js = (FRONTEND / "js" / script).read_text()
    handler = re.search(
        rf"{button}\.addEventListener\('click', async \(\) => \{{(.*?)\n\s*\}}\);",
        js,
        re.S,
    )
    assert handler, f"{button} handler not found"
    body = handler.group(1)
    assert ".signOut()" in body
    assert "if (!result.ok)" in body
    assert "clearAuth();" not in body


@pytest.fixture()
def client(db_session_factory, monkeypatch):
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
    with TestClient(app) as c:
        yield c


def _register(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "email": "signout.user@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "Sign Out",
        },
    )
    assert resp.status_code == 200, resp.text
    assert client.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME)
    assert client.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)


def test_logout_then_reload_is_signed_out(client):
    _register(client)
    assert client.get("/api/auth/me").status_code == 200

    assert client.post("/api/auth/logout").status_code == 200

    # "Reload": the browser only has whatever cookies survived.
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401


def test_logout_works_after_access_token_expired(client):
    _register(client)
    # Simulate a lapsed access token: only the refresh cookie remains.
    refresh_cookie = client.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)
    client.cookies.clear()
    client.cookies.set(settings.AUTH_COOKIE_REFRESH_NAME, refresh_cookie)

    resp = client.post("/api/auth/logout")
    assert resp.status_code == 200
    cleared = resp.headers.get_list("set-cookie")
    for name in (settings.AUTH_COOKIE_ACCESS_NAME, settings.AUTH_COOKIE_REFRESH_NAME):
        header = next(h for h in cleared if h.startswith(f"{name}="))
        assert "Max-Age=0" in header or "expires=Thu, 01 Jan 1970" in header
