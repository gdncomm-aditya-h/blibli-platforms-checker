# adit-qa-feature-parity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Claude Code skill that runs the same steps in the same order on iOS, Android and web, and returns a per-step platform-parity verdict with screenshot evidence.

**Architecture:** The repo root is the skill folder (install = clone into `~/.claude/skills/adit-qa-feature-parity`). `SKILL.md` tells Claude how to run intake, drive each platform and judge each step. Small Python scripts do the mechanical parts: artifact resolution and build, device control, evidence capture, verdict computation, and rendering reports from one `results.json`.

**Tech Stack:** Python 3 standard library only (`unittest` for tests), shell tools `xcrun simctl` and `adb`, Jira through the Atlassian MCP.

**Spec:** `docs/superpowers/specs/2026-11-16-adit-qa-feature-parity-design.md`

## Global Constraints

- Skill name `adit-qa-feature-parity`; command `/adit-qa-feature-parity <KEY>`.
- Python 3, standard library only. No pip installs.
- iOS simulator and Android emulator only. No physical devices.
- Web runs at viewport 375x812.
- Verdicts are exactly `MATCH`, `DIFF`, `MISSING`, `BLOCKED`, plus `N/A` for a step that applies to fewer than two platforms.
- `report.md` is mandatory on every run. HTML, PPTX and Jira comment are optional and offered at the start of the run.
- Artifact priority: (1) existing .ipa/.app/.apk given by the QA or found in configured globs; (2) build from the project path in config; (3) ask the QA.
- Login: the QA signs in once per platform and the skill waits. The skill never types, stores or reads passwords.
- Every step on every platform has a screenshot.
- Same environment and same account on all platforms.
- Example output committed to the repo is sanitized.

## Review Focus

1. A platform that crashed mid-run leaves no result for a step. Expected: that step is `BLOCKED`, nothing crashes. (Task 2)
2. A screenshot file is missing when the report is rendered. Expected: placeholder text, no broken image, no crash. (Task 7)
3. Observed text contains `<script>`, `|` or backticks. Expected: escaped in HTML and in the MD table. (Tasks 6, 7)
4. Zero steps, or every step applies to one platform only. Expected: summary shows zeros or `N/A`, report says so. (Tasks 2, 6)
5. Several simulators or adb devices are available and the config names none. Expected: preflight reports the choices and stops, never picks silently. (Tasks 4, 5)

Day-one risks that can change the plan: subagents cannot reach MCP tools, web screenshots cannot be saved to a file, an `.ipa` is a device build that will not run on a simulator. Task 1 settles all three first.

---

### Task 1: Day-one spike (throwaway, findings only)

**Files:**
- Create: `docs/spike-findings.md`

**Interfaces:**
- Produces: answers that later tasks read: `parallel: yes|no`, `web_screenshot_method`, `android_driver_ok: yes|no`, `jira_attach: yes|no`, `python_version`.

- [ ] **Step 1: Check the machine.** Run `python3 --version`, `xcrun simctl list devices booted`, `adb devices`. Expected: Python 3.9 or newer, at least one simulator and one emulator listed. Record versions and device names.
- [ ] **Step 2: Android driver.** On the emulator, run `adb shell uiautomator dump /sdcard/u.xml && adb pull /sdcard/u.xml`. Expected: XML containing visible screen text. Record `android_driver_ok`.
- [ ] **Step 3: Subagent tool access.** From a subagent, take an iOS screenshot with the simulator tool and open the web page with a browser tool. Expected: both succeed. Record `parallel`.
- [ ] **Step 4: Web screenshot to file.** Find a way to save a web screenshot to a path (try the chrome-devtools screenshot tool with a file path, else `screencapture`). Expected: a PNG on disk. Record `web_screenshot_method`.
- [ ] **Step 5: iOS artifact type.** For the owner's `.ipa`, unzip `Payload/*.app/Info.plist` and read `DTPlatformName`. Expected: `iphonesimulator` means installable on a simulator; `iphoneos` means it is not. Record the result.
- [ ] **Step 6: Jira.** Check whether the Atlassian MCP comment accepts markdown and whether it can attach files. Record `jira_attach`.
- [ ] **Step 7: Write `docs/spike-findings.md` and commit** (`git init` first if the repo does not exist; message `docs: day-one spike findings`).

### Task 2: Config, results core and CLI skeleton

**Files:**
- Create: `scripts/run.py`, `scripts/adit_parity/__init__.py`, `scripts/adit_parity/config.py`, `scripts/adit_parity/results.py`, `scripts/adit_parity/cli.py`, `config.example.json`
- Test: `tests/test_config.py`, `tests/test_results.py`

**Interfaces:**
- Produces:
  - `config.load_config(path: str) -> dict`; raises `config.ConfigError` if any key at any depth is named `password`, `passwd`, `token` or `secret` (case-insensitive).
  - Config keys: `environment: str`, `output_dir: str`, `web: {url: str, viewport: "375x812"}`, `ios: {bundle_id, artifact_globs: [str], project_path, build_cmd, simulator}`, `android: {package, artifact_globs, project_path, build_cmd, device}`, `allowed_differences: [str]`.
  - `results.VERDICTS = ("MATCH","DIFF","MISSING","BLOCKED","N/A")`.
  - `results.compute_verdict(step: dict) -> str`, `results.finalize(data: dict) -> dict`, `results.load(path: str) -> dict`, `results.save(path: str, data: dict) -> None`.
  - `cli.main(argv: list[str]) -> int`, subcommand `finalize <run_dir>`.
- results.json shape (field names are fixed here for all tasks):
  - `run: {ticket, title, environment, started_at}`
  - `platforms: {ios|android|web: {artifact|url, device, os}}`
  - `steps: [{id, action, expected, applies_to: [str], results: {<platform>: {status: "done"|"not_reached"|"blocked", observed: {texts: [str], elements: [str], values: {str: str}}, shot: <path relative to run dir, e.g. "report/shots/ios-S1.png">, notes}}, verdict, diffs: [{aspect: "reached"|"wording"|"elements"|"order"|"values", detail, allowed: bool}]}]`
  - `summary: {MATCH, DIFF, MISSING, BLOCKED, N/A}` (counts).

- [ ] **Step 1: Write failing tests.** `tests/test_results.py` with these named tests (a helper `mk(applies, statuses, diffs=())` builds a step):
  - `test_match_when_all_done_no_diffs` → `"MATCH"`
  - `test_diff_when_unallowed_diff` → `"DIFF"`
  - `test_allowed_diff_is_still_match` → `"MATCH"`
  - `test_missing_when_a_platform_not_reached` → `"MISSING"`
  - `test_blocked_beats_missing` → `"BLOCKED"`
  - `test_missing_platform_result_is_blocked` (applies to ios+android, only ios present) → `"BLOCKED"`
  - `test_single_platform_step_is_na` → `"N/A"`
  - `test_finalize_counts_summary` → two steps (MATCH, DIFF) give `{"MATCH":1,"DIFF":1,"MISSING":0,"BLOCKED":0,"N/A":0}`
  - `test_zero_steps_summary_all_zero`
  - `tests/test_config.py`: `test_password_key_rejected_nested` (`{"ios":{"password":"x"}}` raises `ConfigError`), `test_example_config_loads` (loads `config.example.json`).
- [ ] **Step 2: Run** `python3 -m unittest discover -s tests`. Expected: fail with import errors.
- [ ] **Step 3: Implement** `config.py` and `results.py` per the interfaces. Verdict order: fewer than two applicable platforms → `N/A`; any applicable platform without a result or with `blocked` → `BLOCKED`; any `not_reached` → `MISSING`; any diff with `allowed` false → `DIFF`; else `MATCH`. `finalize` sets every step's verdict and the summary.
- [ ] **Step 4: Implement** `cli.main` with `finalize <run_dir>` (loads `<run_dir>/results.json`, finalizes, saves) and `scripts/run.py` that adds its own folder to `sys.path` and calls `cli.main(sys.argv[1:])`. Write `config.example.json` with Blibli placeholders and no secrets.
- [ ] **Step 5: Run tests.** Expected: all pass.
- [ ] **Step 6: Commit** `feat: config and results core`.

### Task 3: Artifact resolution and build

**Files:**
- Create: `scripts/adit_parity/runner.py`, `scripts/adit_parity/artifacts.py`
- Test: `tests/test_artifacts.py`

**Interfaces:**
- Consumes: `config.load_config` dict.
- Produces:
  - `runner.run(cmd: list[str], cwd: str | None = None, check: bool = True) -> str` (wraps `subprocess.run`, returns stdout). Every later function that shells out takes a `run=runner.run` argument so tests can fake it.
  - `artifacts.Resolution` dataclass: `platform: str, kind: "file"|"build"|"ask", path: str | None, build_cmd: str | None, note: str`.
  - `artifacts.resolve_artifact(platform: str, cfg: dict, given: str | None = None) -> Resolution`
  - `artifacts.ios_runs_on_simulator(path: str) -> bool` (reads `DTPlatformName` from `Info.plist` of an `.app` directory or inside an `.ipa` zip; true only for `iphonesimulator`).
  - `artifacts.build_artifact(platform: str, cfg: dict, run=runner.run) -> Resolution`; raises `artifacts.ArtifactError` if nothing is found after the build.

- [ ] **Step 1: Write failing tests.**
  - `test_given_path_wins`, `test_newest_glob_match_wins` (two files, different mtimes).
  - `test_build_when_no_file_and_project_path_set` → `kind == "build"` and `build_cmd` from config.
  - `test_ask_when_no_file_and_no_project_path` → `kind == "ask"`.
  - `test_ios_device_ipa_is_skipped` → an `.ipa` zip whose plist has `DTPlatformName: iphoneos`, plus a `project_path`, gives `kind == "build"` and a `note` containing `device build`.
  - `test_ios_simulator_app_accepted` → `.app` dir with `iphonesimulator` plist gives `kind == "file"`.
  - `test_build_runs_cmd_in_project_path_then_finds_artifact` → fake `run` records `cwd` equal to `project_path` and the command is `["/bin/sh","-c",build_cmd]`.
  - `test_build_raises_when_still_nothing` → `ArtifactError`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** the above. Use `plistlib` and `zipfile`. Android needs no platform check.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Commit** `feat: artifact resolution and build`.

### Task 4: Device wrappers and evidence capture

**Files:**
- Create: `scripts/adit_parity/devices.py`, `scripts/adit_parity/ios.py`, `scripts/adit_parity/android.py`
- Modify: `scripts/adit_parity/cli.py` (add `shot`, `android-dump`, `android-tap`)
- Test: `tests/test_devices.py`

**Interfaces:**
- Consumes: `runner.run`.
- Produces:
  - `devices.DeviceError`; `devices.select_device(candidates: list[str], wanted: str | None, kind: str) -> str` (one candidate → it; `wanted` present → it; otherwise `DeviceError` whose message lists all candidates).
  - `ios.list_booted(run=runner.run) -> list[str]` (UDIDs from `xcrun simctl list devices booted -j`), `ios.install(udid, app_path, run=...)`, `ios.launch(udid, bundle_id, run=...)`, `ios.screenshot(udid, out_path, run=...)`.
  - `android.list_devices(run=...) -> list[str]` (serials in state `device` from `adb devices`), `android.install(serial, apk, run=...)`, `android.launch(serial, package, run=...)`, `android.screenshot(serial, out_path, run=...)`.
  - `android.parse_ui_dump(xml: str) -> list[dict]` with keys `text`, `resource_id`, `clickable: bool`, `center: (int, int)`; `android.dump_ui(serial, run=...) -> list[dict]`; `android.tap_text(serial, text, run=...) -> bool` (False if no node has that text).
  - CLI: `run.py shot ios|android <out_path> --config <c>`, `run.py android-dump --config <c>` (prints JSON), `run.py android-tap <text> --config <c>`.

- [ ] **Step 1: Write failing tests** (fake `run` records argv):
  - `test_select_device_single`, `test_select_device_many_raises_listing_all` (message contains every serial), `test_select_device_wanted_missing_raises`.
  - `test_ios_install_argv` → `["xcrun","simctl","install",udid,app]`; `test_ios_launch_argv` → `["xcrun","simctl","launch",udid,bundle]`; `test_ios_screenshot_argv` → `["xcrun","simctl","io",udid,"screenshot",out]`.
  - `test_android_install_argv` → `["adb","-s",serial,"install","-r",apk]`; `test_android_launch_argv` uses `monkey -p <package> -c android.intent.category.LAUNCHER 1`.
  - `test_parse_ui_dump_centers`: a node with `text="Add to cart"` and `bounds="[100,200][300,400]"` gives `center == (200, 300)`.
  - `test_tap_text_false_when_absent`, `test_tap_text_taps_center` (argv `["adb","-s",serial,"shell","input","tap","200","300"]`).
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** the modules with `uiautomator dump /sdcard/parity_ui.xml` then `adb exec-out cat` to read it, and `adb exec-out screencap -p` redirected to a file for screenshots.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Manual check** on the real emulator and simulator: `run.py shot android /tmp/a.png`, `run.py shot ios /tmp/i.png`, `run.py android-dump`. Expected: two valid PNGs and a JSON list containing on-screen text.
- [ ] **Step 6: Commit** `feat: device wrappers and evidence capture`.

### Task 5: Preflight and prepare

**Files:**
- Create: `scripts/adit_parity/preflight.py`
- Modify: `scripts/adit_parity/cli.py` (add `preflight`, `prepare`)
- Test: `tests/test_preflight.py`

**Interfaces:**
- Consumes: `artifacts.resolve_artifact`, `artifacts.build_artifact`, `devices.select_device`, `ios.*`, `android.*`.
- Produces:
  - `preflight.run_preflight(cfg: dict, given: dict[str, str], run=runner.run, http_check=preflight.http_reachable) -> dict` returning `{"ios": {...}, "android": {...}, "web": {...}}`; each entry has `ready: bool` and `problems: list[str]`; ios/android entries also carry `resolution` and `device`.
  - `preflight.http_reachable(url: str) -> bool` (any HTTP response, including 401/403, counts as reachable).
  - `preflight.format_table(report: dict) -> str`.
  - `preflight.prepare(platform: str, cfg: dict, given: str | None, run=runner.run) -> dict` (resolve; build if `kind == "build"`; select device; install; launch; returns `{"device", "artifact"}`).
  - CLI: `run.py preflight --config <c> [--ios PATH] [--android PATH]` exits 0 when all ready, 2 otherwise; `run.py prepare ios|android --config <c>`.

- [ ] **Step 1: Write failing tests.**
  - `test_all_ready`.
  - `test_no_artifact_no_project_reports_ask` → problem text contains `ask`.
  - `test_two_android_devices_no_wanted_lists_choices` (Review Focus 5) → problem lists both serials, `ready` false.
  - `test_web_unreachable_is_problem`.
  - `test_format_table_has_row_per_platform`.
  - `test_prepare_builds_then_installs_then_launches_in_order` → recorded command order: build, install, launch.
  - `test_cli_preflight_exit_code_2_when_not_ready`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** per the interfaces.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Commit** `feat: preflight and prepare`.

### Task 6: Markdown report

**Files:**
- Create: `scripts/adit_parity/render_md.py`
- Modify: `scripts/adit_parity/cli.py` (add `report`, which finalizes then writes `report.md`)
- Test: `tests/test_render_md.py`

**Interfaces:**
- Consumes: finalized results dict.
- Produces: `render_md.render_md(data: dict) -> str`; CLI `run.py report <run_dir>` writes `<run_dir>/report.md`.

- [ ] **Step 1: Write failing tests** using a fixture results dict with one MATCH step and one DIFF step:
  - `test_summary_counts_present`, `test_each_step_has_verdict_line` (contains `S2` and `DIFF`).
  - `test_diff_detail_listed_with_aspect` (contains `wording` and the detail text).
  - `test_pipe_in_text_is_escaped` (Review Focus 3): observed text `a|b` renders as `a\|b` inside tables.
  - `test_zero_steps_says_no_steps` (Review Focus 4): output contains `No steps`.
  - `test_screenshots_linked_relative`: links start with `report/shots/`, never `/`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** `render_md` as plain string building: title, run info, summary table, then per step a table with one row per platform (status, observed texts, screenshot link) and a bullet list of diffs. Written so an agent can read it without the images.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Commit** `feat: markdown report`.

### Task 7: HTML report and bundle

**Files:**
- Create: `scripts/adit_parity/render_html.py`
- Modify: `scripts/adit_parity/cli.py` (`report` also writes `report/index.html` and the zip; flag `--no-html`)
- Test: `tests/test_render_html.py`

**Interfaces:**
- Consumes: finalized results dict, run directory.
- Produces: `render_html.render_html(data: dict, run_dir: str) -> str`; `render_html.make_zip(run_dir: str) -> str` (returns the zip path `<run_dir>/<KEY>-<timestamp>.zip`, built from `results.json`, `report.md`, `report/`).

- [ ] **Step 1: Write failing tests** (temp run dir with a 1x1 PNG at `report/shots/ios-S1.png`):
  - `test_one_column_per_applicable_platform`.
  - `test_existing_shot_uses_relative_src_and_file_exists` (src is `shots/ios-S1.png`, relative to `report/`).
  - `test_missing_shot_renders_placeholder` (Review Focus 2): contains `no screenshot`, contains no `<img` for that cell, no exception.
  - `test_script_tag_in_observed_text_is_escaped` (Review Focus 3): output contains `&lt;script&gt;`, never a raw `<script>` from data.
  - `test_no_absolute_paths_in_html`: the run dir path string is not in the output.
  - `test_verdict_classes_present` (a CSS class per verdict so DIFF rows are red).
  - `test_zip_contains_expected_members`: `results.json`, `report.md`, `report/index.html`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** with inline CSS, no external assets or scripts. Summary banner with the four counts, then the step matrix with the platforms side by side, differing aspects highlighted, `<video>` elements for `report/video/<platform>.mp4` when the file exists.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Manual check:** run `report` on a hand-made run dir, open `report/index.html` through `file://` in a browser. Expected: readable matrix, red DIFF row, images load.
- [ ] **Step 6: Commit** `feat: html report and zip bundle`.

### Task 8: SKILL.md and defaults

**Files:**
- Create: `SKILL.md`, `defaults/allowed_differences.md`
- Test: `tests/test_skill.py`

**Interfaces:**
- Consumes: the CLI subcommands from Tasks 2 to 7 (`preflight`, `prepare`, `shot`, `android-dump`, `android-tap`, `finalize`, `report`).
- Produces: the skill Claude follows. Run directory layout `parity-runs/<KEY>/<timestamp>/` as in the spec. Canonical flow file `flow.json`: `{"title": str, "steps": [{"id": "S1", "action": str, "expected": str, "applies_to": ["ios","android","web"]}]}`.

- [ ] **Step 1: Write failing tests.** `test_frontmatter_name_and_description` (name is exactly `adit-qa-feature-parity`, description non-empty); `test_every_script_path_mentioned_exists` (each `scripts/...` path in `SKILL.md` exists on disk); `test_defaults_file_lists_back_button_picker_status_bar_keyboard_permission_prompt`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Write `SKILL.md`** with these sections, in order: when to use; inputs (Jira key via MCP, pasted test cases, or steps); intake (produce `flow.json`, show it, ask the QA to confirm once, unless the user said to skip); extras question (HTML default yes, PPTX default no, Jira comment default no); preflight and prepare (artifact priority, build when needed, ask only when nothing is available); login pause (open each app and the web page, tell the QA to sign in, wait for confirmation, check signed-in state, mark a signed-out platform BLOCKED); run (one subagent per platform when the spike says `parallel: yes`, else in turn; per step: act, save a screenshot to `report/shots/<platform>-<id>.png`, record `observed` and `status`; iOS via the simulator tool, Android via the helper commands, web via the method in `docs/spike-findings.md` at 375x812); compare (fill `diffs` per step, marking `allowed: true` for items matching `defaults/allowed_differences.md` or config `allowed_differences`); finalize and report (`run.py report`, then open `report/index.html`); publish (see Task 10). Rules block: never type, store or read passwords; every step needs a screenshot; never mark a step MATCH without observing it on every applicable platform.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Dry run.** In a fresh Claude Code session with the skill installed, run `/adit-qa-feature-parity` on a three-step manual flow against the real simulator, emulator and web page. Expected: a run directory with `results.json` and `report.md`. Fix `SKILL.md` wording where Claude stumbled.
- [ ] **Step 6: Commit** `feat: skill instructions and default allowed differences`.

### Task 9: Video recording (second priority)

**Files:**
- Modify: `scripts/adit_parity/ios.py`, `scripts/adit_parity/android.py`, `scripts/adit_parity/cli.py`, `SKILL.md`
- Test: `tests/test_devices.py`

**Interfaces:**
- Produces: CLI `run.py record start ios|android <out.mp4>` and `run.py record stop ios|android`; the process id is kept in `<out>.pid`; Android records on the device (`adb shell screenrecord`, 180 second limit per file) and pulls the file on stop; iOS uses `xcrun simctl io <udid> recordVideo <out>` and stops with an interrupt signal.

- [ ] **Step 1: Write failing tests:** `test_record_start_argv_ios`, `test_record_start_argv_android`, `test_record_stop_without_pid_file_is_error`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** and add the start and stop calls around each platform run in `SKILL.md`.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Manual check:** record 10 seconds on each platform. Expected: two playable `.mp4` files.
- [ ] **Step 6: Commit** `feat: video recording`.

### Task 10: Jira comment

**Files:**
- Create: `scripts/adit_parity/render_jira.py`
- Modify: `scripts/adit_parity/cli.py` (add `jira <run_dir>`), `SKILL.md`
- Test: `tests/test_render_jira.py`

**Interfaces:**
- Produces: `render_jira.render_jira(data: dict) -> str` (markdown: one-line verdict, counts table, then only the non-MATCH steps with their diffs; no local file paths); CLI `run.py jira <run_dir>` prints it.

- [ ] **Step 1: Write failing tests:** `test_lists_only_non_match_steps`, `test_all_match_says_all_steps_match`, `test_no_absolute_paths`.
- [ ] **Step 2: Run tests.** Expected: fail.
- [ ] **Step 3: Implement** `render_jira`. In `SKILL.md`: when the QA chose the Jira extra, print the comment text, wait for the QA to confirm, then post it with the Atlassian MCP `addOrEditJiraIssueComment`. Attach the zip only if the spike recorded `jira_attach: yes`; otherwise tell the QA where the zip is.
- [ ] **Step 4: Run tests.** Expected: pass.
- [ ] **Step 5: Manual check:** post to a test ticket after confirming the text. Expected: comment visible on the ticket.
- [ ] **Step 6: Commit** `feat: jira comment`.

### Task 11: Demo kit, README and example

**Files:**
- Create: `README.md`, `docs/demo-script.md`, `examples/sample-run/` (sanitized `results.json`, `report.md`, `report/index.html`, `report/shots/`)

**Interfaces:**
- Consumes: the whole skill.

- [ ] **Step 1: Pick the demo flow.** About six steps, at least one diff known beforehand, using the existing `.ipa` and `.apk`. Write it into `docs/demo-script.md` with the five-minute script from the spec: run the command, show the platforms driving, open the HTML report, land on the red diff.
- [ ] **Step 2: Rehearse twice live.** Expected: a complete run under two minutes each time, and the diff shows red. Keep the better run as the pre-recorded fallback (screen recording plus its run directory).
- [ ] **Step 3: Build `examples/sample-run/`** from the better run. Remove or blur anything internal (account names, customer data, internal URLs). Run `python3 scripts/run.py report examples/sample-run` and confirm it regenerates the reports.
- [ ] **Step 4: Write `README.md`:** what it is, the pitch line, install (`git clone <repo> ~/.claude/skills/adit-qa-feature-parity`), config, usage, output layout, a screenshot of the HTML report, limits (simulator and emulator only, `.ipa` must be a simulator build).
- [ ] **Step 5: Run all tests** (`python3 -m unittest discover -s tests`). Expected: all pass.
- [ ] **Step 6: Commit** `docs: readme, demo script and sample run`.

### Task 12: PPTX export (stretch, only if tasks 1 to 11 are done)

**Files:**
- Modify: `SKILL.md`

- [ ] **Step 1: Add the PPTX extra to `SKILL.md`:** when chosen, Claude uses the `anthropic-skills:pptx` skill to build `report.pptx` from `results.json`: one summary slide, then one slide per non-MATCH step with the platform screenshots side by side. No new Python dependency.
- [ ] **Step 2: Manual check:** run it on the sample run. Expected: a deck that opens in Keynote and shows the diff slide.
- [ ] **Step 3: Commit** `feat: pptx extra`.

---

## Self-review notes

- **Spec coverage:** intake, extras question, login pause, artifact priority and build, parallel runs, allowed differences, web viewport, all verdicts, MD mandatory, HTML, zip, Jira with confirmation, videos, demo kit, README and sample are each owned by a task. Figma is dropped as a stretch not worth planning. Word is skipped per the spec.
- **One deliberate deviation:** the repo root is the skill folder, which makes install a single `git clone`.
- **New finding not in the spec:** an `.ipa` is often a device build that cannot run on a simulator. Task 3 detects it and falls back to building, and Task 1 checks the owner's real `.ipa`.
