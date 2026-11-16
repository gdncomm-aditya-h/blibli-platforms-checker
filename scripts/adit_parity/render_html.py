from __future__ import annotations

import html
import os
import re
import zipfile

from . import results as results_mod

CSS = """
body{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:24px;color:#1b1b1f;background:#f6f7f9}
h1{margin:0 0 4px}.meta{color:#666;margin-bottom:16px}
.banner{display:flex;gap:12px;margin:16px 0 24px}
.pill{padding:8px 16px;border-radius:8px;font-weight:600;background:#e4e6eb}
.pill.verdict-MATCH{background:#d6f5df}.pill.verdict-DIFF{background:#ffd9d9}
.pill.verdict-MISSING{background:#ffe9c2}.pill.verdict-BLOCKED{background:#e2d9ff}
.step{background:#fff;border-radius:10px;padding:16px;margin-bottom:20px;border-left:6px solid #aaa}
.step.verdict-MATCH{border-color:#2e9e57}.step.verdict-DIFF{border-color:#d93636}
.step.verdict-MISSING{border-color:#e09b1a}.step.verdict-BLOCKED{border-color:#7a5af8}
.cols{display:flex;gap:16px;flex-wrap:wrap}.col{flex:1;min-width:200px}
.col img,.col video{max-width:100%;border:1px solid #ddd;border-radius:6px}
.none{padding:40px 8px;text-align:center;background:#eee;border-radius:6px;color:#777}
.diffs li.bad{color:#b42318}.diffs li.ok{color:#666}
"""


def _e(value) -> str:
    return html.escape(str(value))


def _rel(shot: str) -> str:
    return os.path.relpath(shot, "report") if shot.startswith("report/") else shot


def render_html(data: dict, run_dir: str) -> str:
    run = data.get("run", {})
    title = _e(run.get("title") or run.get("ticket") or "Parity run")
    out = [f"<!doctype html><html><head><meta charset=\"utf-8\"><title>{title}</title><style>{CSS}</style></head><body>",
           f"<h1>Platform parity: {title}</h1>",
           f"<div class=\"meta\">Ticket {_e(run.get('ticket') or '-')} · {_e(run.get('environment') or '-')}"
           f" · {_e(run.get('started_at') or '-')}</div>", "<div class=\"banner\">"]
    for verdict, count in data.get("summary", {}).items():
        out.append(f"<div class=\"pill verdict-{verdict.replace('/', '')}\">{_e(verdict)}: {count}</div>")
    out.append("</div>")

    videos = [p for p in data.get("platforms", {}) if os.path.exists(os.path.join(run_dir, "report", "video", f"{p}.mp4"))]
    if videos:
        out.append("<h2>Recordings</h2><div class=\"cols\">")
        for p in videos:
            out.append(f"<div class=\"col\"><h3>{_e(p)}</h3><video controls src=\"video/{_e(p)}.mp4\"></video></div>")
        out.append("</div>")

    steps = data.get("steps", [])
    if not steps:
        out.append("<p>No steps were run.</p>")
    for step in steps:
        verdict = step.get("verdict", "?").replace("/", "")
        out.append(f"<section class=\"step verdict-{_e(verdict)}\"><h2>{_e(step['id'])} · {_e(step.get('verdict', '?'))}"
                   f" · {_e(step['action'])}</h2><p>Expected: {_e(step['expected'])}</p><div class=\"cols\">")
        for platform in results_mod.applicable(step):
            res = (step.get("results") or {}).get(platform) or {}
            out.append(f"<div class=\"col\" data-platform=\"{_e(platform)}\"><h3>{_e(platform)} · {_e(res.get('status', 'no result'))}</h3>")
            shot = res.get("shot", "")
            if shot and os.path.exists(os.path.join(run_dir, shot)):
                out.append(f"<img src=\"{_e(_rel(shot))}\" alt=\"{_e(platform)} {_e(step['id'])}\">")
            else:
                out.append("<div class=\"none\">no screenshot</div>")
            texts = res.get("observed", {}).get("texts", [])
            if texts:
                out.append("<ul>" + "".join(f"<li>{_e(t)}</li>" for t in texts) + "</ul>")
            out.append("</div>")
        out.append("</div>")
        if step.get("diffs"):
            out.append("<ul class=\"diffs\">")
            for d in step["diffs"]:
                cls = "ok" if d.get("allowed") else "bad"
                note = " (allowed)" if d.get("allowed") else ""
                out.append(f"<li class=\"{cls}\"><b>{_e(d['aspect'])}</b>{note}: {_e(d['detail'])}</li>")
            out.append("</ul>")
        out.append("</section>")
    out.append("</body></html>")
    return "\n".join(out)


def make_zip(run_dir: str) -> str:
    from . import results

    run = results.load(os.path.join(run_dir, "results.json")).get("run", {})
    stamp = re.sub(r"[^0-9A-Za-z]+", "", run.get("started_at") or "") or "run"
    key = re.sub(r"[^0-9A-Za-z_-]+", "", run.get("ticket") or "") or "run"
    path = os.path.join(run_dir, f"{key}-{stamp}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("results.json", "report.md"):
            if os.path.exists(os.path.join(run_dir, name)):
                z.write(os.path.join(run_dir, name), name)
        for folder, _, files in os.walk(os.path.join(run_dir, "report")):
            for f in files:
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, run_dir))
    return path
