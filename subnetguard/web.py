"""Zero-dependency web UI (stdlib http.server).

GET /            -> dashboard, scenario picker
GET /?s=collusion&seed=7
GET /api/report?s=sybil  -> JSON
"""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .report import report_dict
from .simulate import SCENARIOS, build_scenario

CSS = """body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:860px;padding:0 1rem;background:#0d1117;color:#e6edf3}
a{color:#58a6ff} .card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:1rem 1.2rem;margin:1rem 0}
.bad{border-color:#f85149} .ok{border-color:#3fb950} code{background:#21262d;padding:.1em .35em;border-radius:4px}
.bar{height:10px;background:#238636;border-radius:5px} table{width:100%;border-collapse:collapse}
td,th{padding:.35rem .5rem;text-align:left;border-bottom:1px solid #30363d}"""


def render_page(scenario: str, seed: int) -> str:
    sc = build_scenario(scenario, seed=seed)
    r = report_dict(sc)
    links = " · ".join(
        f'<a href="/?s={s}&seed={seed}">{s}</a>' for s in SCENARIOS)
    rows = "".join(
        f"<tr><td>miner {e['miner']}</td><td>{e['emission_share']:.2%}</td>"
        f"<td>quality {e['quality']}</td>"
        f"<td style='width:40%'><div class='bar' style='width:{min(100, e['emission_share']*400):.0f}%'></div></td></tr>"
        for e in r["top_emissions"])
    if r["findings"]:
        findings = "".join(
            f"<div class='card bad'><b>[{html.escape(f['kind'])}]</b> "
            f"{html.escape(f['detail'])}</div>" for f in r["findings"])
    else:
        findings = "<div class='card ok'>No gaming pattern detected.</div>"
    gt = r["ground_truth_check"]
    return f"""<!doctype html><html><head><meta charset=utf-8>
<title>SubnetGuard — {html.escape(scenario)}</title><style>{CSS}</style></head><body>
<h1>🛡️ SubnetGuard</h1>
<p>Incentive-gaming detector for Bittensor-style subnets. Scenario: <b>{html.escape(scenario)}</b> (seed {seed})</p>
<p>{links}</p>
<h2>Top emissions</h2><table>{rows}</table>
<h2>Findings ({len(r['findings'])})</h2>{findings}
<p>Ground-truth check: expected <code>{html.escape(json.dumps(gt['expected']))}</code>
caught <code>{html.escape(json.dumps(gt['caught']))}</code>
false positives <b>{gt['false_positives']}</b>, missed <b>{gt['missed']}</b></p>
<p><a href="/api/report?s={scenario}&seed={seed}">JSON API</a></p>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = parse_qs(u.query)
        scenario = q.get("s", ["mixed"])[0]
        if scenario not in SCENARIOS:
            scenario = "mixed"
        try:
            seed = int(q.get("seed", ["42"])[0])
        except ValueError:
            seed = 42
        if u.path == "/api/report":
            body = json.dumps(report_dict(build_scenario(scenario, seed=seed)), indent=2)
            ctype = "application/json"
        else:
            body, ctype = render_page(scenario, seed), "text/html; charset=utf-8"
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep console clean
        pass


def serve(port: int = 8765) -> None:
    print(f"SubnetGuard UI on http://localhost:{port}/  (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
