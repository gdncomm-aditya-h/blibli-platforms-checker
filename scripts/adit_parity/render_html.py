"""The report page. index.html is the primary output of every run: one self-contained file, no network.

Each panel is built on its own. A panel that fails shows an error box and the rest of the page still renders.
"""
from __future__ import annotations

import html
import os
import re
import urllib.parse
import zipfile

from . import analyze, report_data
from . import results as results_mod

CSS = """
:root{color-scheme:light;--bg:#f6f7f9;--card:#fff;--ink:#1c2230;--mute:#5b6577;--line:#e2e6ee;--accent:#2563eb;
--ok:#157f4b;--okbg:#e3f5ec;--bad:#b42318;--badbg:#fdeceb;--warn:#9a6700;--warnbg:#fff4d6;--info:#5b3fc4;--infobg:#efeafc;
--cache:#0e7490;--cachebg:#dff3f8}
:root[data-theme=dark]{color-scheme:dark;--bg:#12151c;--card:#1b1f29;--ink:#e8ebf2;--mute:#9aa4b8;--line:#2d3342;--accent:#6b9bff;
--ok:#5fd39a;--okbg:#14301f;--bad:#ff8a80;--badbg:#3a1a18;--warn:#f2c14e;--warnbg:#3a2f10;--info:#b7a3ff;--infobg:#2a2250;
--cache:#6dd3ea;--cachebg:#10303a}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#12151c;--card:#1b1f29;--ink:#e8ebf2;
--mute:#9aa4b8;--line:#2d3342;--accent:#6b9bff;--ok:#5fd39a;--okbg:#14301f;--bad:#ff8a80;--badbg:#3a1a18;--warn:#f2c14e;
--warnbg:#3a2f10;--info:#b7a3ff;--infobg:#2a2250;--cache:#6dd3ea;--cachebg:#10303a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
a{color:var(--accent)}
header.top{position:sticky;top:0;z-index:5;background:var(--card);border-bottom:1px solid var(--line);display:flex;gap:16px;
align-items:center;padding:10px 20px;flex-wrap:wrap}
header.top h1{font-size:16px;margin:0}
.layout{display:grid;grid-template-columns:200px 1fr;gap:20px;max-width:1280px;margin:0 auto;padding:20px}
.layout.single{grid-template-columns:1fr;max-width:1100px}
nav.side{position:sticky;top:64px;align-self:start;display:flex;flex-direction:column;gap:2px}
nav.side a{padding:6px 10px;border-radius:6px;text-decoration:none;color:var(--ink)}
nav.side a:hover{background:var(--line)}
main{min-width:0}
section.panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:18px}
section.panel>h2{margin:0 0 4px;font-size:17px}
.sub{color:var(--mute);margin:0 0 14px;font-size:13px}
.chip{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:600;white-space:nowrap;background:var(--line);color:var(--mute)}
.chip.verdict-MATCH,.chip.verdict-CORRECT{background:var(--okbg);color:var(--ok)}
.chip.verdict-DIFF,.chip.verdict-INCORRECT-UI,.chip.verdict-INCORRECT-MAPPING,.chip.verdict-PLATFORM-DIFF{background:var(--badbg);color:var(--bad)}
.chip.verdict-MISSING,.chip.verdict-UNVERIFIABLE,.chip.verdict-BLIND-DIFF,.chip.verdict-BLIND-MATCH{background:var(--warnbg);color:var(--warn)}
.chip.verdict-BLOCKED,.chip.verdict-SHARED-DEFECT{background:var(--infobg);color:var(--info)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:12px 0}
.stat{border:1px solid var(--line);border-radius:10px;padding:10px 12px}.stat b{display:block;font-size:22px}
.kv{display:grid;grid-template-columns:150px 1fr;gap:4px 12px;font-size:14px}.kv dt{color:var(--mute)}.kv dd{margin:0}
.step{border:1px solid var(--line);border-left:6px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:14px}
.step.verdict-MATCH{border-left-color:var(--ok);background:var(--card)}.step.verdict-DIFF{border-left-color:var(--bad);background:var(--card)}
.step.verdict-MISSING{border-left-color:var(--warn);background:var(--card)}.step.verdict-BLOCKED{border-left-color:var(--info);background:var(--card)}
.step h3{margin:0 0 4px;font-size:15px}
.cols{display:flex;gap:16px;flex-wrap:wrap}.col{flex:1;min-width:200px}.col h4{margin:8px 0}
.col img,.col video{max-width:100%;border:1px solid var(--line);border-radius:6px}
.none{padding:40px 8px;text-align:center;background:var(--bg);border-radius:6px;color:var(--mute)}
.chip.cls-MAPPING{background:var(--badbg);color:var(--bad)}.chip.cls-UI{background:var(--warnbg);color:var(--warn)}.chip.cls-DATA{background:var(--infobg);color:var(--info)}
.meas td,.meas th{padding:3px 8px;font-size:13px}.slot-bad{color:var(--bad);font-weight:600}
.tree{overflow-x:auto}.tree svg text{font:12px system-ui,sans-serif;fill:var(--ink)}
.node.ok rect{fill:var(--okbg);stroke:var(--ok)}.node.bad rect{fill:var(--badbg);stroke:var(--bad)}
.node.warn rect{fill:var(--warnbg);stroke:var(--warn)}.node.info rect{fill:var(--infobg);stroke:var(--info)}
.node.root rect{fill:var(--card);stroke:var(--line)}.tree path{fill:none;stroke:var(--mute);stroke-width:1.5}
.why{margin:0;padding-left:18px;font-size:13px;color:var(--mute)}
.diffs{padding-left:18px}.diffs li.bad{color:var(--bad)}.diffs li.ok{color:var(--mute)}
.err{border:1px solid var(--bad);background:var(--badbg);color:var(--bad);border-radius:8px;padding:10px 12px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--mute);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
button.t{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:8px;padding:6px 10px;font:inherit;cursor:pointer}
@media (max-width:860px){.layout{grid-template-columns:1fr}nav.side{position:static;flex-direction:row;flex-wrap:wrap}}
@media print{header.top,nav.side,button.t{display:none}.layout{display:block}section.panel{break-inside:avoid}}
"""

# Static script, no run data in it. Reads what the CSS applies, so the label cannot disagree with the page.
THEME_JS = """
(function(){var r=document.documentElement,b=document.getElementById('theme');if(!b)return;
var t=null;try{t=localStorage.getItem('pp-theme')}catch(e){}
function cur(){return getComputedStyle(r).colorScheme.indexOf('dark')>-1?'dark':'light'}
function paint(){var d=cur()==='dark';b.textContent=d?'\\u2600 Light':'\\u263E Dark';
b.setAttribute('aria-label',d?'Switch to light mode':'Switch to dark mode')}
if(t==='light'||t==='dark')r.dataset.theme=t;
b.onclick=function(){var n=cur()==='dark'?'light':'dark';r.dataset.theme=n;try{localStorage.setItem('pp-theme',n)}catch(e){}paint()};
paint()})();
"""


def _e(value) -> str:
    return html.escape(str(value))


def _slug(verdict) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "-", str(verdict)).strip("-")


def _chip(verdict) -> str:
    return f'<span class="chip verdict-{_slug(verdict)}">{_e(verdict)}</span>'


def _rel(shot: str) -> str:
    return os.path.relpath(shot, "report") if shot.startswith("report/") else shot


def _panel(pid: str, title: str, body: str, sub: str = "") -> str:
    sub_html = f'<p class="sub">{sub}</p>' if sub else ""
    return f'<section class="panel" id="p-{pid}"><h2>{_e(title)}</h2>{sub_html}{body}</section>'


def _safe(pid: str, title: str, build) -> str:
    try:
        return build()
    except Exception as exc:  # one broken panel must not take the page down
        return _panel(pid, title, f'<div class="err">This panel failed to render: {_e(type(exc).__name__)}: {_e(exc)}</div>')


def _page(title: str, nav: str, body: str, single: bool = False) -> str:
    layout = "layout single" if single else "layout"
    nav_html = f'<nav class="side" aria-label="Panels">{nav}</nav>' if nav else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{_e(title)}</title>'
            f'<style>{CSS}</style></head><body>'
            f'<header class="top"><h1>Parity Pilot</h1><button class="t" id="theme" type="button"></button></header>'
            f'<div class="{layout}">{nav_html}<main>{body}</main></div><script>{THEME_JS}</script></body></html>')


def _summary_panel(data: dict) -> str:
    run = data.get("run", {})
    title = run.get("title") or run.get("ticket") or "Parity run"
    stats = "".join(f'<div class="stat"><b>{_e(count)}</b>{_chip(verdict)}</div>' for verdict, count in data.get("summary", {}).items())
    platforms = ", ".join(_e(p) for p in data.get("platforms", {})) or "-"
    mock = run.get("mock") or {}
    mock_html = (" ".join(f'<span class="chip verdict-{"CORRECT" if st == "active" else "UNVERIFIABLE"}">{_e(p)} {_e(st)}</span>'
                          for p, st in mock.items())
                 if mock else "not checked: data may differ between platforms")
    kv = (f'<dl class="kv"><dt>Ticket</dt><dd>{_e(run.get("ticket") or "-")}</dd>'
          f'<dt>Environment</dt><dd>{_e(run.get("environment") or "-")}</dd>'
          f'<dt>Started</dt><dd>{_e(run.get("started_at") or "-")}</dd>'
          f'<dt>Platforms</dt><dd>{platforms}</dd><dt>Mock</dt><dd>{mock_html}</dd></dl>')
    return _panel("summary", f"Platform parity: {title}", f'<div class="stats">{stats}</div>{kv}')


def _step_html(step: dict, run_dir: str) -> str:
    verdict = step.get("verdict", "?")
    out = [f'<section class="step verdict-{_slug(verdict)}"><h3>{_e(step["id"])} · {_e(verdict)} · {_e(step["action"])}</h3>'
           f'<p class="sub">Expected: {_e(step["expected"])}</p><div class="cols">']
    for platform in results_mod.applicable(step):
        res = (step.get("results") or {}).get(platform) or {}
        out.append(f'<div class="col" data-platform="{_e(platform)}"><h4>{_e(platform)} · {_e(res.get("status", "no result"))}</h4>')
        shot = res.get("shot", "")
        if shot and os.path.exists(os.path.join(run_dir, shot)):
            out.append(f'<img src="{_e(_rel(shot))}" alt="{_e(platform)} {_e(step["id"])}">')
        else:
            out.append('<div class="none">no screenshot</div>')
        texts = res.get("observed", {}).get("texts", [])
        if texts:
            out.append("<ul>" + "".join(f"<li>{_e(t)}</li>" for t in texts) + "</ul>")
        out.append("</div>")
    out.append("</div>")
    if step.get("diffs"):
        out.append('<ul class="diffs">')
        for d in step["diffs"]:
            cls = "ok" if d.get("allowed") else "bad"
            note = " (allowed)" if d.get("allowed") else ""
            klass = f'<span class="chip cls-{_slug(d["class"])}">{_e(d["class"])}</span> ' if d.get("class") else ""
            out.append(f'<li class="{cls}">{klass}<b>{_e(d["aspect"])}</b>{note}: {_e(d["detail"])}</li>')
        out.append("</ul>")
    if step.get("measures"):
        out.append(_measures_html(step["measures"]))
    out.append("</section>")
    return "".join(out)


def _measures_html(measures: dict) -> str:
    platforms = sorted({p for per in measures.values() for p in per})
    head = "".join(f"<th>{_e(p)}</th>" for p in platforms)
    rows = "".join("<tr><td>" + _e(name) + "</td>" + "".join(
        f"<td>{_e(analyze.fmt_number(per[p]['w']))} × {_e(analyze.fmt_number(per[p]['h']))} {_e(per[p]['unit'])}</td>" if p in per else "<td>-</td>" for p in platforms)
        + "</tr>" for name, per in sorted(measures.items()))
    return f'<table class="meas"><thead><tr><th>Element (w × h)</th>{head}</tr></thead><tbody>{rows}</tbody></table>'


def _compare_panel(data: dict, run_dir: str) -> str:
    steps = data.get("steps", [])
    body = "".join(_step_html(s, run_dir) for s in steps) if steps else "<p>No steps were run.</p>"
    return _panel("compare", "Compare", body, "Same step on every applicable platform, with the screenshot and what was seen.")


def _data_panel(data: dict, run_dir: str) -> str:
    blocks = []
    for step in data.get("steps", []):
        rows = step.get("mapping")
        if not rows:
            continue
        body = ""
        for row in rows:
            ok = row["expected"] in row["slots"]
            slots = ", ".join(row["slots"]) or "not on screen"
            seen = {True: "yes", False: "NO", None: "-"}[row.get("in_traffic")]
            body += (f'<tr><td>{_e(row["platform"])}</td><td><code>{_e(row["field"])}</code></td><td>{_e(row["marker"])}</td>'
                     f'<td>{_e(row["expected"])}</td><td class="{"" if ok else "slot-bad"}">{_e(slots)}</td><td>{_e(seen)}</td></tr>')
        blocks.append(f'<h3>{_e(step["id"])} · {_e(step["action"])}</h3><table><thead><tr><th>Platform</th><th>API field</th><th>Marker</th>'
                      f'<th>Expected slot</th><th>Shown in</th><th>In API response</th></tr></thead><tbody>{body}</tbody></table>')
    if not blocks:
        return _panel("data", "Data", "<p>No marker evidence. Run <code>ingest</code> and <code>analyze</code> to fill this panel.</p>")
    return _panel("data", "Data", "".join(blocks), "A marker value is unique per API field. If it shows in a different slot, that is a mapping bug. If it is not in the API response, the mock did not apply.")


_NODE = {"CORRECT": "ok", "INCORRECT-UI": "bad", "INCORRECT-MAPPING": "bad", "UNVERIFIABLE": "warn", "BLOCKED": "info"}
_WORST = ("INCORRECT-MAPPING", "INCORRECT-UI", "BLOCKED", "UNVERIFIABLE", "CORRECT")


def _region_verdicts(step: dict) -> dict:
    """{region: {platform: result}} from step['correctness'] = {platform: {region: result}}."""
    out = {}
    for platform, regions in (step.get("correctness") or {}).items():
        for region, res in regions.items():
            out.setdefault(region, {})[platform] = res
    return out


def _tree_svg(step: dict) -> str:
    regions = _region_verdicts(step)
    names = sorted(regions)
    w = max(260, 150 * len(names) + 10)
    root_x = w / 2 - 60
    parts = [f'<svg viewBox="0 0 {w} 150" width="{w}" role="img" aria-label="Regions of step {_e(step["id"])}">',
             f'<g class="node root"><rect x="{root_x}" y="6" width="120" height="36" rx="8"/>'
             f'<text x="{w / 2}" y="28" text-anchor="middle">{_e(step["id"])}</text></g>']
    for i, name in enumerate(names):
        x = 10 + i * 150
        worst = next((v for v in _WORST if any(r["verdict"] == v for r in regions[name].values())), "UNVERIFIABLE")
        label = ", ".join(f"{p} {regions[name][p]['verdict']}" for p in sorted(regions[name]))
        parts.append(f'<path d="M{w / 2} 42 V70 H{x + 65} V90"/>'
                     f'<g class="node {_NODE[worst]}"><title>{_e(label)}</title><rect x="{x}" y="90" width="130" height="44" rx="8"/>'
                     f'<text x="{x + 65}" y="110" text-anchor="middle">{_e(name[:18])}</text>'
                     f'<text x="{x + 65}" y="126" text-anchor="middle">{_e(worst.lower())}</text></g>')
    return "".join(parts) + "</svg>"


def _regions_panel(data: dict, run_dir: str) -> str:
    blocks = [f'<h3>{_e(s["id"])} · {_e(s["action"])}</h3><div class="tree">{_tree_svg(s)}</div>'
              for s in data.get("steps", []) if s.get("correctness")]
    if not blocks:
        return _panel("regions", "Region diagram", "<p>No region verdicts. Run <code>correctness</code> to fill this panel.</p>")
    return _panel("regions", "Region diagram", "".join(blocks), "Each box is a region of the screen, coloured by its worst verdict across platforms. Hover for each platform.")


def _finding_text(f: dict) -> str:
    unit = f" {f['unit']}" if f.get("unit") else ""
    src = ", ".join(f.get("source") or []) or "the source"
    if f.get("property") == "present":
        return f"{f['element']} is missing; {src} says it is on the screen"
    return f"{f['element']} {f['property']}: found {f.get('actual')}{unit}, {src} says {f.get('expected')}{unit}"


def _sources_panel(data: dict, run_dir: str) -> str:
    rows = ""
    for step in data.get("steps", []):
        for region, per in sorted(_region_verdicts(step).items()):
            labels = sorted({s for res in per.values() for s in res.get("sources", [])})
            cells = "".join(f'<div>{_e(p)} {_chip(per[p]["verdict"])}</div>' for p in sorted(per))
            why = []
            for p in sorted(per):
                res = per[p]
                if res.get("reason"):
                    why.append(f"{p}: {res['reason']}")
                why += [f"{p}: {_finding_text(f)}" for f in res.get("findings", [])]
                why += [f"{p}: {c['element']} {c['property']}: " + " vs ".join(f"{k} {v}" for k, v in c["values"].items())
                        for c in res.get("conflicts", [])]
            why_html = '<ul class="why">' + "".join(f"<li>{_e(w)}</li>" for w in dict.fromkeys(why)) + "</ul>" if why else "-"
            rows += (f'<tr><td>{_e(step["id"])}</td><td>{_e(region)}</td><td>{_e("; ".join(labels) or "none found")}</td>'
                     f'<td>{cells}</td><td>{why_html}</td></tr>')
    if not rows:
        return _panel("sources", "Sources", "<p>No source verdicts. Fill <code>sources.json</code> and run <code>correctness</code>.</p>")
    table = ('<table><thead><tr><th>Step</th><th>Region</th><th>Sources used</th><th>Verdict</th><th>Why</th></tr></thead>'
             f'<tbody>{rows}</tbody></table>')
    return _panel("sources", "Sources", table, "What each verdict was judged against. Sources that disagree are listed, not resolved.")


def _evidence_panel(data: dict, run_dir: str) -> str:
    videos = [p for p in data.get("platforms", {}) if os.path.exists(os.path.join(run_dir, "report", "video", f"{p}.mp4"))]
    if not videos:
        return _panel("evidence", "Evidence", "<p>No recordings. Screenshots are in the Compare panel.</p>")
    cols = "".join(f'<div class="col"><h4>{_e(p)}</h4><video controls src="video/{_e(p)}.mp4"></video></div>' for p in videos)
    return _panel("evidence", "Evidence", f'<div class="cols">{cols}</div>', "Screen recordings.")


PANELS = (
    ("summary", "Summary", lambda d, r: _summary_panel(d)),
    ("compare", "Compare", _compare_panel),
    ("regions", "Region diagram", _regions_panel),
    ("data", "Data", _data_panel),
    ("sources", "Sources", _sources_panel),
    ("evidence", "Evidence", _evidence_panel),
)


def render_html(data: dict, run_dir: str) -> str:
    run = data.get("run", {})
    title = run.get("title") or run.get("ticket") or "Parity run"
    nav = "".join(f'<a href="#p-{pid}">{_e(label)}</a>' for pid, label, _ in PANELS)
    body = "".join(_safe(pid, label, lambda build=build: build(data, run_dir)) for pid, label, build in PANELS)
    return _page(f"Platform parity: {title}", nav, body)


def render_runs_home(runs: list) -> str:
    """runs: [(relative folder, report data)] from report_data.load_runs."""
    rows = []
    for rel, data in runs:
        run = data.get("run", {})
        link = "/".join(urllib.parse.quote(part) for part in rel.replace(os.sep, "/").split("/")) + "/report/index.html"
        counts = " ".join(f"{_e(v)} {_e(n)}" for v, n in data.get("summary", {}).items() if n)
        rows.append(f'<tr><td><a href="{_e(link)}">{_e(run.get("ticket") or rel)}</a></td><td>{_e(run.get("title") or "-")}</td>'
                    f'<td>{_e(run.get("started_at") or "-")}</td><td>{_e(", ".join(data.get("platforms", {})) or "-")}</td>'
                    f'<td>{counts or "-"}</td></tr>')
    table = ("<table><thead><tr><th>Ticket</th><th>Title</th><th>Started</th><th>Platforms</th><th>Result</th></tr></thead>"
             f'<tbody>{"".join(rows)}</tbody></table>') if rows else "<p>No runs yet.</p>"
    body = _panel("runs", "All runs", table, "One row per run, newest first. Rebuilt after every run.")
    return _page("Parity Pilot runs", "", body, single=True)


def write_runs_home(runs_root: str) -> str:
    os.makedirs(runs_root, exist_ok=True)
    path = os.path.join(runs_root, "index.html")
    page = render_runs_home(report_data.load_runs(runs_root))
    with open(path, "w") as f:
        f.write(page)
    return path


def make_zip(run_dir: str) -> str:
    from . import results

    run = results.load(os.path.join(run_dir, "results.json")).get("run", {})
    stamp = re.sub(r"[^0-9A-Za-z]+", "", run.get("started_at") or "") or "run"
    key = re.sub(r"[^0-9A-Za-z_-]+", "", run.get("ticket") or "") or "run"
    path = os.path.join(run_dir, f"{key}-{stamp}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("results.json", report_data.FILE_NAME, "report.md"):
            if os.path.exists(os.path.join(run_dir, name)):
                z.write(os.path.join(run_dir, name), name)
        for folder, _, files in os.walk(os.path.join(run_dir, "report")):
            for f in files:
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, run_dir))
    return path
