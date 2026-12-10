"""AUD-07: the beta admin page renders participant fields as text.

Runs the page's own render functions in Node against a minimal fake DOM.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parents[2] / "frontend" / "beta-admin.html"
NODE = shutil.which("node")

HOSTILE = {
    "id": 7,
    "full_name": "<img src=x onerror=alert(1)>",
    "email": 'x"><script>alert(2)</script>@example.com',
    "phone": "'); alert(3); //",
    "university": 'O\'Brien "Uni" <b>&amp;</b>',
    "year_of_study": "4<i>",
    "field_of_study": "</td><td>injected",
    "status": 'pending" onmouseover="alert(4)',
    "signed_up_at": "2026-12-01T00:00:00",
    "last_active_at": None,
    "profile_completed": False,
    "jobs_viewed": 0,
    "jobs_saved": 0,
    "jobs_applied": 0,
}

HARNESS = r"""
const vm = require('vm');
const [src, userJson] = process.argv.slice(-2);
const user = JSON.parse(userJson);
const created = [], htmlWrites = [], calls = [];
function mk(tag) {
  const n = { tag, children: [], dataset: {}, style: {}, listeners: {}, className: '',
    _text: '', colSpan: 1,
    set textContent(v) { this._text = String(v); }, get textContent() { return this._text; },
    set innerHTML(v) { htmlWrites.push(String(v)); this._html = String(v); },
    appendChild(c) { this.children.push(c); return c; },
    append(...cs) { cs.forEach(c => this.children.push(c)); },
    replaceChildren() { this.children = []; },
    addEventListener(t, fn) { this.listeners[t] = fn; } };
  n.style.cssText = '';
  created.push(n); return n;
}
const nodes = { universityBreakdown: mk('div'), recentUsersTable: mk('tbody') };
const ctx = { document: { createElement: mk, getElementById: id => nodes[id] },
  Date, Math, Number, String, Set, Object, console,
  sendWhatsAppToUser: (...a) => calls.push(['wa', ...a]),
  viewUserDetails: (...a) => calls.push(['view', ...a]) };
vm.createContext(ctx);
vm.runInContext(src, ctx);
ctx.renderUsersTable([user]);
ctx.renderUniversityBreakdown({ [user.university]: 3 });
const texts = created.map(n => n._text);
const buttons = created.filter(n => n.tag === 'button');
buttons.forEach(b => b.listeners.click && b.listeners.click());
const row = nodes.recentUsersTable.children[0];
console.log(JSON.stringify({ tags: [...new Set(created.map(n => n.tag))], texts, htmlWrites,
  calls, rowStatus: row.dataset.status,
  classes: created.map(n => n.className).filter(Boolean) }));
"""


def _functions_source() -> str:
    html = PAGE.read_text()
    script = html[html.index("// AUD-07") : html.index("        // Filter functions")]
    # Top-level `function`/`var` declarations become context globals in vm.
    return script.replace("const KNOWN_STATUSES", "var KNOWN_STATUSES")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_participant_fields_render_as_text(tmp_path):
    out = subprocess.run(
        [NODE, "-e", HARNESS, "--", _functions_source(), json.dumps(HOSTILE)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert out.returncode == 0, out.stderr[-2000:]
    result = json.loads(out.stdout.strip().splitlines()[-1])

    # Only plain structural elements are created; no element comes from user data.
    assert set(result["tags"]) <= {"div", "span", "p", "tr", "td", "button", "tbody"}
    # Hostile values appear verbatim as text nodes.
    for field in ("full_name", "email", "university", "field_of_study"):
        assert HOSTILE[field] in result["texts"], field
    # innerHTML is used only for the fixed engagement badge markup.
    assert result["htmlWrites"] and all(
        "alert" not in w and "<img" not in w for w in result["htmlWrites"]
    )
    # Unknown status values fall back to a safe class and label.
    assert result["rowStatus"] == "pending"
    assert all("onmouseover" not in c for c in result["classes"])
    # Click handlers receive the raw values instead of interpolated JS.
    assert ["wa", HOSTILE["phone"], HOSTILE["full_name"]] in result["calls"]
    assert ["view", HOSTILE["id"]] in result["calls"]
