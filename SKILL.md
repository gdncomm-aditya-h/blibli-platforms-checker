---
name: adit-qa-feature-parity
description: Run the same steps in the same order on iOS, Android and web, then report per-step platform parity (MATCH, DIFF, MISSING, BLOCKED) with screenshot evidence in a mandatory local HTML report. Optionally judge each platform against Figma, the API spec and tickets, compare the platforms, and record PM decisions (see the two sub-skills). Use when QA gives a ticket, test cases or steps and wants to check a feature or flow across all platforms. Command /adit-qa-feature-parity <KEY>.
---

# adit-qa-feature-parity

One ticket in, a platform-parity verdict out, with evidence. Helper scripts live in `scripts/`; call them as `python3 <this skill's folder>/scripts/run.py <command>`.

## Rules

- Never type, store or read passwords. The QA signs in themselves.
- Every step on every platform needs a screenshot.
- Never write MATCH for a step you did not observe on every applicable platform.
- Same environment and same account on all platforms.
- `report/index.html` is the report and is always produced. A run without it is not finished. `report.md`, the Jira comment and the zip are built from the same data. Everything else is optional.

## 1. Intake

Input is a Jira key (read it with the Atlassian MCP `getJiraIssue`), pasted test cases, or plain steps. Turn it into `flow.json`:

```json
{"title": "Add to cart", "steps": [
  {"id": "S1", "action": "Open the product page", "expected": "Product name and price show", "applies_to": ["ios", "android", "web"]}
]}
```

`applies_to` lists the platforms a step makes sense on (a push-permission prompt is not on web). Show the steps and ask the QA to confirm once, unless they said to skip.

Then ask which extras they want: PowerPoint (default no), Jira comment (default no). The HTML report is not optional.

## 2. Preflight and prepare

Config comes from `config.json` in the working folder (copy `config.example.json`).

0. Create the run folder first (its path is in section 4) so preflight can save into it.
1. Run `run.py preflight --config config.json --run-dir <run folder> [--ios PATH] [--android PATH]`. It checks the artifact, the device and the web URL, and prints a table.
2. Artifact priority: an existing .ipa/.app/.apk (given by the QA or found in `artifact_globs`); else build from `project_path`; else ask the QA. An iOS `.ipa` that is a device build cannot run on a simulator, so it is skipped and the project is built.
3. If `config.json` has a `mock` section, `preflight` also checks that the mock is active on each platform (see `docs/mock-adapter.md`). A platform with the mock off is not ready: stop and tell the QA. `--run-dir` saves the result as `preflight.json`, and `report` copies the mock status into the report by itself.
4. If several simulators or devices are available, `preflight` stops and lists them. Ask the QA which one and set it in the config (`ios.simulator`, `android.device`).
5. For each mobile platform run `run.py prepare ios|android --config config.json [--artifact PATH]` (pass the same path the QA gave to `preflight`). It builds if needed, installs and launches, and prints the device id and artifact.

When the mock is used, run `run.py markers <run folder> --fields <API field names>` once and give the values in `markers.json` to the mocker. See `docs/mock-adapter.md`.

## 3. Login pause

Open the iOS app, the Android app and the web page. Tell the QA: "Sign in on each platform with the same test account, then tell me when you are done." Wait. Then look at each screen: a platform that is still signed out gets every step marked `blocked`.

## 4. Run

Create the run folder `parity-runs/<KEY>/<YYYYMMDD-HHMMSS>/` with `report/shots/`. Run the steps on each platform in order (one platform at a time; run platforms in parallel only if the QA says subagents can reach the tools). For each step on each platform:

1. Do the action.
2. Save a screenshot to `<run folder>/report/shots/<platform>-<step id>.png`, and write `shot` in `results.json` as the relative path `report/shots/<platform>-<step id>.png` (never an absolute path).
   - iOS: `run.py shot ios <run folder>/report/shots/ios-<step id>.png --config config.json`. Drive the app with the iOS simulator tool, using the device id from `prepare`.
   - Android: `run.py shot android <run folder>/report/shots/android-<step id>.png --config config.json`. Read the screen with `run.py android-dump --config config.json` (text, resource ids, centers) and tap with `run.py android-tap "<exact text>" --config config.json`.
   - Web: use the chrome-devtools tools. Resize the page to 375x812 first. Save with `take_screenshot` and `filePath` set to the absolute path `<run folder>/report/shots/web-<step id>.png`.
3. Record what you saw: the visible texts, the key elements, and any values (prices, counts, dates).
4. Set the status: `done`, `not_reached` (this platform has no way to do the step), or `blocked` (crash, tool failure, signed out). If a step is blocked or not reached, still try the later steps; mark them `blocked` if they cannot run.

Video (optional but recommended on mobile): before the first step run `run.py record start ios|android <run folder>/report/video/<platform>.mp4 --config config.json`, and after the last step run `run.py record stop ios|android <run folder>/report/video/<platform>.mp4 --config config.json`. Android records at most 180 seconds per file.

### Evidence for mapping and UI differences (when the capture tools exist)

For each step and platform, store what was captured: `run.py ingest structure|traffic <run folder> <platform> <step id> <file>` (format in `docs/schema/README.md`). Write `expected.json` from the API spec. Then run `run.py analyze <run folder> --config config.json`. It adds `MAPPING`, `DATA` and `UI` differences with numbers to `results.json` and fills the Data panel. Do not copy these into `diffs` by hand.

## 5. Compare

For each step compare the platforms on five aspects: `reached`, `wording`, `elements`, `order`, `values`. Add a `diffs` entry for each difference: `{"aspect": "wording", "detail": "iOS says X, Android says Y", "allowed": false}`. Set `allowed: true` only when the difference matches `defaults/allowed_differences.md` or the config's `allowed_differences`.

Write `results.json` in the run folder:

```json
{"run": {"ticket": "KEY", "title": "...", "environment": "uatb", "started_at": "2026-11-16T10:30:00"},
 "platforms": {"ios": {"device": "slot-a"}, "android": {"device": "emulator-5554"}, "web": {"url": "https://..."}},
 "steps": [{"id": "S1", "action": "...", "expected": "...", "applies_to": ["ios", "android"],
   "results": {"ios": {"status": "done", "observed": {"texts": ["..."], "elements": ["..."], "values": {"price": "10.000"}},
                       "shot": "report/shots/ios-S1.png", "notes": ""}},
   "diffs": []}]}
```

Do not write `verdict` or `summary`; the script computes them.

## 5b. Correctness against sources of truth

To judge each platform against Figma, the API spec and tickets instead of only against each other, use `skills/platform-correctness/SKILL.md`. Its results land in the same `results.json` (`correctness` per step) and the same report page. To then compare the platforms with each other and record PM decisions, use `skills/platform-compare/SKILL.md`. See `docs/schema/README.md`.

## 6. Report

Run `run.py report <run folder> --runs-root parity-runs` (decisions come from `parity-runs/decisions.json` when it exists). It writes `report-data.json`, `report/index.html` (mandatory), `report.md`, a `.zip`, and rebuilds `parity-runs/index.html`, the list of all runs. If it prints an error the run is not finished: fix the cause and run it again. Open `report/index.html` for the QA and tell them the verdict counts and the steps that differ.

## 7. Publish to Jira (only if the QA chose it)

1. Run `run.py jira <run folder>` and show the QA the comment text.
2. Wait for the QA to confirm. Never post without it.
3. Post it with the Atlassian MCP `addOrEditJiraIssueComment` (markdown).
4. Attach the zip with `uploadAttachmentToJiraIssue` (two phases: call with `filePath` to get an upload command, run it, then call again with the `fileId`). If the attach fails, tell the QA where the zip is.

## 8. PowerPoint (only if the QA chose it)

Use the `anthropic-skills:pptx` skill to build `report.pptx` in the run folder from `results.json`: one summary slide with the verdict counts, then one slide per step that is not MATCH, with the platform screenshots side by side and the differences listed. Do not add a Python dependency for this.
