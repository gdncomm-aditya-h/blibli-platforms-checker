from __future__ import annotations

import argparse
import json
import os

from . import analyze, android, artifacts, compare, config, correctness, decisions, devices, environments, evidence, ios, mock, mocks, platform_picker, preflight, recording, render_html, render_jira, render_md, report_data, results, runner, sections


def _finalize(args) -> int:
    path = os.path.join(args.run_dir, "results.json")
    results.save(path, results.finalize(results.load(path)))
    return 0


def _android_serial(cfg: dict) -> str:
    return devices.select_device(android.list_devices(), cfg.get("android", {}).get("device"), "android device")


def _shot(args) -> int:
    cfg = config.load_config(args.config)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    if args.platform == "ios":
        ios.screenshot(ios.select_simulator(cfg.get("ios", {}).get("simulator")), args.out)
    else:
        android.screenshot(_android_serial(cfg), args.out)
    return 0


def _android_dump(args) -> int:
    print(json.dumps(android.dump_ui(_android_serial(config.load_config(args.config))), indent=2))
    return 0


def _android_tap(args) -> int:
    return 0 if android.tap_text(_android_serial(config.load_config(args.config)), args.text) else 1


def _merge_preflight_mock(data: dict, run_dir: str) -> None:
    """Fill run.mock from preflight.json unless the results already say."""
    pf_path = os.path.join(run_dir, "preflight.json")
    run = data.setdefault("run", {})
    if "mock" in run or not os.path.exists(pf_path):
        return
    with open(pf_path) as f:
        saved = json.load(f)
    found = {p: e["mock"] for p, e in saved.items() if isinstance(e, dict) and "mock" in e}
    if found:
        run["mock"] = found


def _report(args) -> int:
    path = os.path.join(args.run_dir, "results.json")
    entries = decisions.load(args.decisions or (os.path.join(args.runs_root, decisions.FILE_NAME) if args.runs_root else None))
    raw = results.load(path)
    decisions.apply_to_results(raw, decisions.lookup(entries))  # so the page, report.md and the runs list agree
    data = results.finalize(raw)
    _merge_preflight_mock(data, args.run_dir)
    results.save(path, data)
    rd = report_data.build(data, entries)
    # The page is mandatory: build it before anything is written, so a failure leaves no half-finished report.
    try:
        page = render_html.render_html(rd, args.run_dir)
    except Exception as exc:
        print(f"error: could not build report/index.html: {type(exc).__name__}: {exc}")
        return 2
    report_data.write(args.run_dir, rd)
    os.makedirs(os.path.join(args.run_dir, "report"), exist_ok=True)
    with open(os.path.join(args.run_dir, "report", "index.html"), "w") as f:
        f.write(page)
    with open(os.path.join(args.run_dir, "report.md"), "w") as f:
        f.write(render_md.render_md(rd, args.run_dir))
    render_html.make_zip(args.run_dir)
    if args.runs_root:
        render_html.write_runs_home(args.runs_root)
    return 0


def _ingest(args) -> int:
    print(evidence.ingest(args.run_dir, args.kind, args.platform, args.step, args.file))
    return 0


def _tolerances(args):
    return config.load_config(args.config).get("tolerances") if args.config and os.path.exists(args.config) else None


def _decided(args) -> dict:
    return decisions.lookup(decisions.load(args.decisions))


def _compare(args) -> int:
    print(json.dumps(compare.compare_run(args.run_dir, _tolerances(args), _decided(args))))
    return 0


def _analyze(args) -> int:
    totals = analyze.analyze_run(args.run_dir, _tolerances(args), _decided(args))
    print(json.dumps(totals))
    return 0


def _correctness(args) -> int:
    tolerances = config.load_config(args.config).get("tolerances") if args.config and os.path.exists(args.config) else None
    print(json.dumps(correctness.judge_run(args.run_dir, tolerances)))
    return 0


def _pick_platforms(args) -> int:
    with open(args.ticket) as f:
        ticket = json.load(f)
    if not isinstance(ticket, dict):
        raise evidence.EvidenceError("the ticket file must be a JSON object")
    print(json.dumps(platform_picker.pick_platforms(ticket), indent=2))
    return 0


def _markers(args) -> int:
    print(json.dumps(mock.write_markers(args.run_dir, args.fields), indent=2))
    return 0


def _runs_index(args) -> int:
    print(render_html.write_runs_home(args.runs_root))
    return 0


def _record(args) -> int:
    cfg = config.load_config(args.config)
    if args.action == "start":
        if args.platform == "ios":
            cmd = ios.record_cmd(ios.select_simulator(cfg.get("ios", {}).get("simulator")), args.out)
        else:
            cmd = android.record_cmd(_android_serial(cfg))
        recording.start(cmd, args.out)
        return 0
    recording.stop(args.out)
    if args.platform == "android":
        android.stop_recording(_android_serial(cfg), args.out)
    return 0


def _jira(args) -> int:
    print(render_jira.render_jira(results.finalize(results.load(os.path.join(args.run_dir, "results.json")))))
    return 0


def _load_optional(path: str) -> dict:
    return config.load_config(path) if os.path.exists(path) else {}


def _env(args) -> int:
    cfg = _load_optional(args.config)
    print(json.dumps(environments.resolve(args.name, cfg.get("environments")), indent=2))
    return 0


def _version(args) -> int:
    cfg = config.load_config(args.config)
    key = "bundle_id" if args.platform == "ios" else "package"
    app_id = cfg.get(args.platform, {}).get(key)
    if not app_id:
        raise config.ConfigError(f"config needs {args.platform}.{key}")
    if args.platform == "ios":
        out = ios.app_version(ios.select_simulator(cfg.get("ios", {}).get("simulator")), app_id)
    else:
        out = android.app_version(_android_serial(cfg), app_id)
    print(json.dumps(out, indent=2))
    return 0


def _mock_prepare(args) -> int:
    cfg = _load_optional(args.config)
    print(json.dumps(mocks.prepare(args.name, args.env, args.dest, cfg.get("environments")), indent=2))
    return 0


def _match_sections(args) -> int:
    print(json.dumps(sections.match_sections(json.loads(args.confirmed), json.loads(args.found)), indent=2))
    return 0


def _preflight(args) -> int:
    cfg = config.load_config(args.config)
    if args.env:
        cfg = environments.apply_to_config(cfg, args.env)
    report = preflight.run_preflight(cfg, {"ios": args.ios, "android": args.android})
    print(preflight.format_table(report))
    if args.run_dir:
        os.makedirs(args.run_dir, exist_ok=True)
        slim = {p: {k: e.get(k) for k in ("ready", "mock", "device") if k in e} for p, e in report.items()}
        with open(os.path.join(args.run_dir, "preflight.json"), "w") as f:
            json.dump(slim, f, indent=2)
            f.write("\n")
    return 0 if all(entry["ready"] for entry in report.values()) else 2


def _prepare(args) -> int:
    print(json.dumps(preflight.prepare(args.platform, config.load_config(args.config), args.artifact), indent=2))
    return 0


def _add_config(parser) -> None:
    parser.add_argument("--config", default="config.json")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="adit-qa-feature-parity")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("finalize", help="compute verdicts and summary in results.json")
    p.add_argument("run_dir")
    p.set_defaults(func=_finalize)

    p = sub.add_parser("report", help="finalize results and write the reports")
    p.add_argument("run_dir")
    p.add_argument("--runs-root", help="also rebuild <runs-root>/index.html, the list of all runs")
    p.add_argument("--decisions", help="decisions.json (default: <runs-root>/decisions.json) shown in the Notes panel")
    p.set_defaults(func=_report)

    p = sub.add_parser("ingest", help="check and store a traffic or UI-structure file for one platform and step")
    p.add_argument("kind", choices=evidence.KINDS)
    p.add_argument("run_dir")
    p.add_argument("platform", choices=evidence.PLATFORMS)
    p.add_argument("step")
    p.add_argument("file")
    p.set_defaults(func=_ingest)

    p = sub.add_parser("analyze", help="sort differences into MAPPING, DATA and UI from the stored evidence")
    p.add_argument("run_dir")
    p.add_argument("--config", default="config.json")
    p.add_argument("--decisions", help="decisions.json from the report page: decided differences are not raised again")
    p.set_defaults(func=_analyze)

    p = sub.add_parser("compare", help="compare platforms using the correctness results (run correctness first)")
    p.add_argument("run_dir")
    p.add_argument("--config", default="config.json")
    p.add_argument("--decisions", help="decisions.json from the report page: decided differences are not raised again")
    p.set_defaults(func=_compare)

    p = sub.add_parser("correctness", help="judge each region on each platform against sources.json")
    p.add_argument("run_dir")
    p.add_argument("--config", default="config.json")
    p.set_defaults(func=_correctness)

    p = sub.add_parser("pick-platforms", help="say which platforms a ticket touches (ticket.json: title, description, labels, components)")
    p.add_argument("ticket")
    p.set_defaults(func=_pick_platforms)

    p = sub.add_parser("markers", help="write markers.json: one unique marker value per API field, for the mock")
    p.add_argument("run_dir")
    p.add_argument("--fields", nargs="+", required=True, help="API field names, for example promo.discountAmount")
    p.set_defaults(func=_markers)

    p = sub.add_parser("runs-index", help="rebuild the page that lists all runs")
    p.add_argument("runs_root")
    p.set_defaults(func=_runs_index)

    p = sub.add_parser("jira", help="print the Jira comment text for a run")
    p.add_argument("run_dir")
    p.set_defaults(func=_jira)

    p = sub.add_parser("shot", help="save a screenshot of the iOS simulator or Android device")
    p.add_argument("platform", choices=["ios", "android"])
    p.add_argument("out")
    _add_config(p)
    p.set_defaults(func=_shot)

    p = sub.add_parser("android-dump", help="print the Android UI element list as JSON")
    _add_config(p)
    p.set_defaults(func=_android_dump)

    p = sub.add_parser("android-tap", help="tap the Android element with this exact text")
    p.add_argument("text")
    _add_config(p)
    p.set_defaults(func=_android_tap)

    p = sub.add_parser("record", help="start or stop a screen recording of the iOS simulator or Android device")
    p.add_argument("action", choices=["start", "stop"])
    p.add_argument("platform", choices=["ios", "android"])
    p.add_argument("out")
    _add_config(p)
    p.set_defaults(func=_record)

    p = sub.add_parser("version", help="print the installed app's build version and number as JSON")
    p.add_argument("platform", choices=["ios", "android"])
    _add_config(p)
    p.set_defaults(func=_version)

    p = sub.add_parser("mock-prepare", help="copy a mock body for T-raffic and print the rule settings")
    p.add_argument("name")
    p.add_argument("--env", required=True)
    p.add_argument("--dest")
    _add_config(p)
    p.set_defaults(func=_mock_prepare)

    p = sub.add_parser("match-sections", help="match confirmed sections to the headings found on a platform")
    p.add_argument("confirmed", help='JSON list of {"id", "name"}')
    p.add_argument("found", help="JSON list of headings in page order")
    p.set_defaults(func=_match_sections)

    p = sub.add_parser("env", help="print the resolved settings for an environment as JSON")
    p.add_argument("name")
    _add_config(p)
    p.set_defaults(func=_env)

    p = sub.add_parser("preflight", help="check artifacts, devices and the web URL")
    p.add_argument("--run-dir", help="also save the result as <run-dir>/preflight.json, so the report can show the mock status")
    p.add_argument("--env")
    p.add_argument("--ios")
    p.add_argument("--android")
    _add_config(p)
    p.set_defaults(func=_preflight)

    p = sub.add_parser("prepare", help="build if needed, install and launch the app")
    p.add_argument("platform", choices=["ios", "android"])
    p.add_argument("--artifact")
    _add_config(p)
    p.set_defaults(func=_prepare)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (environments.UnknownEnvironment, mocks.MockError, devices.DeviceError, config.ConfigError, artifacts.ArtifactError, recording.RecordingError,
            results.ResultsError, runner.CommandError, evidence.EvidenceError, report_data.ReportDataError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"error: {exc}")
        return 2
