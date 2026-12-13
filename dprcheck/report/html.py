"""Self-contained HTML report (no external assets)."""
import html
from collections import Counter
from ..models import REVIEW_FLAG

COL = {"Critical": "#b3261e", "Major": "#c77700", "Minor": "#8a7b00", "Advisory": "#1f5f99"}
CSS = """body{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f5f6f8;color:#1b1f24}
header{background:#1f3a5f;color:#fff;padding:18px 28px}h1{margin:0;font-size:22px}
.flag{background:#fff3cd;border-left:5px solid #c77700;padding:8px 14px;margin:14px 28px;font-weight:600}
main{padding:0 28px 40px}.cards{display:flex;gap:12px;margin:14px 0;flex-wrap:wrap}
.card{background:#fff;border-radius:8px;padding:12px 18px;min-width:120px;box-shadow:0 1px 3px #0002}
.card b{font-size:26px;display:block}
.obs{background:#fff;border-radius:8px;margin:12px 0;box-shadow:0 1px 3px #0002;border-left:6px solid #888}
.obs h3{margin:0;padding:12px 16px 4px;font-size:16px}.obs .meta{padding:0 16px;color:#555;font-size:12px}
.obs .body{padding:6px 16px 14px}.tag{display:inline-block;color:#fff;border-radius:4px;padding:1px 8px;font-size:12px;margin-right:6px}
table.ev{border-collapse:collapse;font-size:12.5px;margin:6px 0;width:100%}table.ev td,table.ev th{border:1px solid #ddd;padding:4px 8px;text-align:left;vertical-align:top}
table.ev th{background:#eef1f5}.lbl{font-weight:600;color:#333}.small{font-size:12px;color:#555}
details{margin:10px 0}summary{cursor:pointer;font-weight:600}"""


def render(obs, log, meta, health=None):
    cnt = Counter(o.severity for o in obs)
    h = [f"<!doctype html><html><head><meta charset='utf-8'><title>DPR Review Assistant report</title><style>{CSS}</style></head><body>",
         "<header><h1>NHAI DPR Review Assistant - validation report</h1><div class='small' style='color:#cfd8e6'>"
         + html.escape(" | ".join(f"{k}: {v}" for k, v in meta.items() if not k.startswith("_"))) + "</div></header>",
         f"<div class='flag'>{html.escape(REVIEW_FLAG)} - every observation below must be verified by the reviewing officer against the source document before use.</div><main>"]
    h.append("<div class='cards'>" + "".join(f"<div class='card'><span style='color:{COL[s]}'>{s}</span><b>{cnt.get(s,0)}</b></div>" for s in COL) +
             f"<div class='card'>Checks run<b>{len(log)}</b></div><div class='card'>Checks passed<b>{sum(1 for l in log if not l.failed)}</b></div></div>")
    for o in obs:
        c = COL[o.severity]
        h.append(f"<div class='obs' style='border-left-color:{c}'><h3>{o.obs_id} &middot; {html.escape(o.title)}</h3>"
                 f"<div class='meta'><span class='tag' style='background:{c}'>{o.severity}</span>{html.escape(o.category)} &middot; rule {o.rule_id} &middot; confidence {o.confidence}</div><div class='body'>")
        h.append(f"<p><span class='lbl'>What is wrong:</span> {html.escape(o.headline)}</p><p><span class='lbl'>Exactly what we found:</span> {html.escape(o.finding)}</p>"
                 f"<p><span class='lbl'>Where to look:</span></p><ul>" + "".join(f"<li>{html.escape(w)}</li>" for w in o.where) + "</ul>"
                 f"<p><span class='lbl'>Why it matters:</span> {html.escape(o.why)}</p><p><span class='lbl'>How to check it yourself:</span> {html.escape(o.check)}</p>"
                 f"<p><span class='lbl'>What to do:</span> {html.escape(o.action)}</p><p class='small'>{html.escape(o.severity)}: {html.escape(o.meaning)}</p>"
                 "<details><summary>Technical detail</summary><table class='ev'><tr><th>Document</th><th>Page</th><th>Reference</th><th>Value extracted</th></tr>")
        for e in o.evidence:
            h.append(f"<tr><td>{html.escape(e.doc)}<div class='small'>{html.escape(e.file)}</div></td><td>{e.page or ''}</td><td>{html.escape(e.ref)}</td><td>{html.escape(e.value)}</td></tr>")
        h.append("</table>")
        h.append(f"<p><span class='lbl'>Requirement / basis:</span> {html.escape(o.requirement)}</p></details></div></div>")
    bad = [v for v in (health or {}).values() if v["status"] != "OK"]
    if bad:
        h.insert(2, "<div class='flag' style='background:#fde8e6;border-color:#b3261e'>Extraction warning - these tables were not recognised, so checks that depend on them were NOT run: " + html.escape("; ".join(f"{v['document']}: {v['item']}" for v in bad)) + "</div>")
    h.append("<details><summary>Extraction health (" + str(len(health or {})) + " tables)</summary><table class='ev'><tr><th>Document</th><th>Table</th><th>Items</th><th>Status</th></tr>" + "".join(f"<tr><td>{html.escape(v['document'])}</td><td>{html.escape(v['item'])}</td><td>{v['count']}</td><td>{v['status']}</td></tr>" for v in (health or {}).values()) + "</table></details>")
    h.append("<details><summary>Checks that were run (" + str(len(log)) + ")</summary><table class='ev'><tr><th>Rule</th><th>Check</th><th>Checked</th><th>Passed</th></tr>")
    for l in log:
        h.append(f"<tr><td>{l.rule_id}</td><td>{html.escape(l.description)}</td><td>{l.checked}</td><td>{l.passed}</td></tr>")
    h.append("</table></details></main></body></html>")
    return "\n".join(h)
