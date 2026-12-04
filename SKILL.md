---
name: adit-qa-feature-parity
description: Run the same steps in the same order on iOS, Android and web, then report per-step platform parity (MATCH, DIFF, MISSING, BLOCKED) with screenshot evidence in a mandatory local HTML report. Optionally judge each platform against Figma, the API spec and tickets, compare the platforms, and record PM decisions (see the two sub-skills). Use when QA gives a ticket, test cases or steps and wants to check a feature or flow across all platforms. Command /adit-qa-feature-parity <KEY>.
---

# adit-qa-feature-parity

One ticket in, a platform-parity verdict out, with evidence. Helper scripts live in `scripts/`; call them as `python3 <this skill's folder>/scripts/run.py <command>`.

## Rules

- Never type, store or read sign-in passwords. The QA signs in themselves. The one exception is the environment-switch passphrase: `run.py env` returns it and you type it into the mobile modal. Never write it to `results.json`, a report or chat.
- Every step on every platform needs a screenshot.
- Never write MATCH for a step you did not observe on every applicable platform.
- One environment, one language (Bahasa Indonesia, `id`) and the same account on all platforms.
- Stop and ask the QA before any step that looks like a purchase, payment, order or other irreversible action on production.
- Never continue on an environment you could not confirm.
- `report/index.html` is the report and is always produced. A run without it is not finished. `report.md`, the Jira comment and the zip are built from the same data. Everything else is optional.

## 0. Environment (first question of every run)

Ask which environment: `production`, `preprod` or `uatb`. Run `run.py env <name> --config config.json`; it prints the web URL, the traffic hosts, the platform menu labels, tap counts and passphrases. If `requires_confirmation` is true (production), warn the QA and get one confirmation.

Recommend T-raffic to the QA (optional): it lets the same mocked data show on every platform. Check it with the T-raffic MCP `get_proxy_status`. Without it the run still works (see section 4a).

## 1. Intake

Input is a Jira key (read it with the Atlassian MCP `getJiraIssue`), pasted test cases, or plain steps. Turn it into `flow.json`:

```json
{"title": "Add to cart", "steps": [
  {"id": "S1", "action": "Open the product page", "expected": "Product name and price show", "applies_to": ["ios", "android", "web"],
   "sections": [{"id": "vouchers", "name": "Vouchers"}]}
]}
```

`applies_to` lists the platforms a step makes sense on (a push-permission prompt is not on web). `sections` is optional and filled in during the run (section 4b). Show the steps and ask the QA to confirm once, unless they said to skip.

Then ask which extras they want: PowerPoint (default no), Jira comment (default no). The HTML report is not optional.

## 2. Preflight and prepare

Config comes from `config.json` in the working folder (copy `config.example.json`).

0. Create the run folder first (its path is in section 4) so preflight can save into it.
1. Run `run.py preflight --config config.json --env <name> --run-dir <run folder> [--ios PATH] [--android PATH]`. It checks the artifact, the device and the web URL of the chosen environment, and prints a table.
2. Artifact priority: an existing .ipa/.app/.apk (given by the QA or found in `artifact_globs`); else build from `project_path`; else ask the QA. An iOS `.ipa` that is a device build cannot run on a simulator, so it is skipped and the project is built.
3. If `config.json` has a `mock` section, `preflight` also checks that the mock is active on each platform (see `docs/mock-adapter.md`). A platform with the mock off is not ready: stop and tell the QA. `--run-dir` saves the result as `preflight.json`, and `report` copies the mock status into the report by itself.
4. If several simulators or devices are available, `preflight` stops and lists them. Ask the QA which one and set it in the config (`ios.simulator`, `android.device`).
5. For each mobile platform run `run.py prepare ios|android --config config.json [--artifact PATH]` (pass the same path the QA gave to `preflight`). It builds if needed, installs and launches, and prints the device id and artifact.
6. Read the build of each mobile app with `run.py version ios|android --config config.json` and record `build_version` and `build_number` under `platforms.<p>` in `results.json`.

When the mock is used, run `run.py markers <run folder> --fields <API field names>` once and give the values in `markers.json` to the mocker. See `docs/mock-adapter.md`.

## 3. Environment, language and login

Order: environment switch, language, login pause.

**Mobile environment switch** (each mobile platform): Account tab, scroll down, About Blibli. Locate the Blibli logo (on Android it is the element described "Blibli logo"; never tap a tab by mistake). Tap the logo the number of times `run.py env` gives: iOS 3 taps opens the environment sheet directly; Android 10 taps opens a passphrase modal, type the passphrase and confirm, then the list appears. Choose the platform's label from `run.py env`. If nothing opens, retry once, take a screenshot, then stop and ask the QA to switch by hand. Do not tap the version text (it turns on a debug log console).

After choosing, iOS shows "Please restart the app to continue": run `xcrun simctl terminate <udid> <bundle id>` then `xcrun simctl launch <udid> <bundle id>`. Android restarts by itself. Either app then shows first-run screens again (onboarding, data-use consent, location): skip or decline, the most privacy-preserving options.

**Confirm the environment**: iOS shows "Current Environment" on the sheet; otherwise read the host the app talks to in T-raffic, or ask the QA what the app shows. Record per platform `environment_confirmed` (true/false) and `environment_confirmed_by` (`app`, `traffic_host`, `qa` or `none`). If none confirms, stop.

**Web**: open the environment's `web_url`. Nothing else to switch.

**Language**: mobile: Account tab, gear button top right, language, Bahasa Indonesia. Web: no switch exists; check that the page texts are Indonesian. Put any language you could not confirm in `run.warnings` and tell the QA.

**Login pause**: open the iOS app, the Android app and the web page. Tell the QA: "Sign in on each platform with the same test account, then tell me when you are done." Wait. Then look at each screen: a platform that is still signed out gets every step marked `blocked`. Signing in comes after the switch because the switch may sign the user out.

## 4. Run

Create the run folder `parity-runs/<KEY>/<YYYYMMDD-HHMMSS>/` with `report/shots/`. Run the steps on each platform in order (one platform at a time; run platforms in parallel only if the QA says subagents can reach the tools). For each step on each platform:

1. Do the action.
2. Take screenshots as described in 4b and save them under `<run folder>/report/shots/`. A step without sections: one screenshot `<platform>-<step id>.png`, `shot` in `results.json` as the relative path `report/shots/<platform>-<step id>.png`. A step with sections: one per section, `shot` per section. Never an absolute path.
   - iOS: `run.py shot ios <run folder>/report/shots/ios-<step id>.png --config config.json`. Drive the app with the iOS simulator tool, using the device id from `prepare`.
   - Android: `run.py shot android <run folder>/report/shots/android-<step id>.png --config config.json`. Read the screen with `run.py android-dump --config config.json` (text, resource ids, centers) and tap with `run.py android-tap "<exact text>" --config config.json`.
   - Web is mweb: use the chrome-devtools tools and `emulate` with the config's `web.viewport` and `web.user_agent` (a mobile user agent). Save with `take_screenshot` and `filePath` set to the absolute path.
3. Record what you saw: the visible texts, the key elements, and any values (prices, counts, dates).
4. Set the status: `done`, `not_reached` (this platform has no way to do the step), or `blocked` (crash, tool failure, signed out). If a step is blocked or not reached, still try the later steps; mark them `blocked` if they cannot run.

Video (optional but recommended on mobile): before the first step run `run.py record start ios|android <run folder>/report/video/<platform>.mp4 --config config.json`, and after the last step run `run.py record stop ios|android <run folder>/report/video/<platform>.mp4 --config config.json`. Android records at most 180 seconds per file.

### 4a. Scroll cap and mocked data

- Never scroll or paginate more than 5 loads on any platform. `pages_loaded` counts the initial page (maximum 5); record it on the section. `finalize` rejects a value above 5.
- If T-raffic is reachable: run `run.py mock-prepare pdp-recommendations --env <name>`. Create a Map Local rule with the T-raffic MCP `create_map_local_rule` from the printed `url_regex`, `body_path`, `method` and `status`, and add each `ssl_hosts` entry with `set_ssl_proxying_host`. Device proxy and certificate setup are in the README. After opening the product page on each platform, check T-raffic shows a flow from that platform served by the rule (`X-Traffic-Map-Local` header). Add `"mock": {"check": {...}}` for T-raffic to `config.json` (see `docs/mock-adapter.md`) so `preflight` proves the mock is active per platform; `report` copies the result into `run.mock`, do not write it yourself. If the mock is not active on every platform, set `value_compared: false` on the recommendation section on all platforms. Delete the rule at the end of the run.
- If T-raffic is not available: set `value_compared: false` on every infinite-scroll section (for example the recommendations at the bottom of the product page) on all platforms, with a note, and tell the QA those sections were not value-compared.

### 4b. Sections and screenshots

- No full-page screenshots. Split each page into sections and take one viewport screenshot per section per platform, after scrolling the section heading into view. Subpages (vouchers sheet, full specification, review list) are sections of their own.
- On the first platform you run, list the headings on the page and propose the sections. Ask the QA to confirm or edit the list (together with the step confirmation) and write it into `flow.json` as `sections: [{id, name}]` (`id` a lowercase ASCII slug).
- On the other platforms collect the headings in page order and run `run.py match-sections '<confirmed json>' '<found json>'`. It maps each section id to a heading index (text first; position only when no heading matched by text and the counts agree, i.e. the page is in another language). A confirmed section with no match is `not_reached` for that platform. A heading with no confirmed section is an `elements` diff.
- Screenshot names: `report/shots/<step id>-<section id>-<platform>.png`. For infinite-scroll sections one screenshot per loaded page, extra pages `report/shots/<step id>-<section id>-p<N>-<platform>.png` (N from 2), listed in `page_shots`.

### Evidence for mapping and UI differences (when the capture tools exist)

For each step and platform, store what was captured: `run.py ingest structure|traffic <run folder> <platform> <step id> <file>` (format in `docs/schema/README.md`). Write `expected.json` from the API spec. Then run `run.py analyze <run folder> --config config.json`. It adds `MAPPING`, `DATA` and `UI` differences with numbers to `results.json` and fills the Data panel. Do not copy these into `diffs` by hand.

## 5. Compare

For each step compare the platforms on five aspects: `reached`, `wording`, `elements`, `order`, `values`. Add a `diffs` entry for each difference: `{"aspect": "wording", "section": "vouchers", "detail": "iOS says X, Android says Y", "allowed": false}` (`section` is optional). A `values` diff on a section marked `value_compared: false` is ignored by the verdict; do not add one. Set `allowed: true` only when the difference matches `defaults/allowed_differences.md` or the config's `allowed_differences`.

Write `results.json` in the run folder:

```json
{"run": {"ticket": "KEY", "title": "...", "environment": "uatb", "language": "id", "started_at": "2026-11-16T10:30:00",
         "warnings": []},
 "platforms": {"ios": {"device": "slot-a", "build_version": "15.1.0", "build_number": "151006",
                       "environment_confirmed": true, "environment_confirmed_by": "app"},
               "android": {"device": "emulator-5554"}, "web": {"url": "https://..."}},
 "steps": [{"id": "S1", "action": "...", "expected": "...", "applies_to": ["ios", "android"],
   "sections": [{"id": "vouchers", "name": "Vouchers"}],
   "results": {"ios": {"status": "done", "observed": {"texts": ["..."], "elements": ["..."], "values": {"price": "10.000"}}, "notes": "",
                       "sections": [{"id": "vouchers", "heading": "Voucher", "status": "done", "shot": "report/shots/S1-vouchers-ios.png",
                                     "notes": "", "observed": {"texts": ["..."], "elements": [], "values": {}},
                                     "value_compared": true, "pages_loaded": 1, "page_shots": []}]}},
   "diffs": []}]}
```

A step without sections keeps a single `shot` per platform result (`"shot": "report/shots/ios-S1.png"`). A step with sections needs no step-level `shot`. Do not write `verdict` or `summary`; the script computes them.

## 5b. Correctness against sources of truth

To judge each platform against Figma, the API spec and tickets instead of only against each other, use `skills/platform-correctness/SKILL.md`. Its results land in the same `results.json` (`correctness` per step) and the same report page. To then compare the platforms with each other and record PM decisions, use `skills/platform-compare/SKILL.md`. See `docs/schema/README.md`.

## 6. Report

Run `run.py report <run folder> --runs-root parity-runs` (decisions come from `parity-runs/decisions.json` when it exists). It writes `report-data.json`, `report/index.html` (mandatory), `report.md`, a `.zip`, and rebuilds `parity-runs/index.html`, the list of all runs. If it prints an error the run is not finished: fix the cause and run it again. Open `report/index.html` for the QA and tell them the verdict counts, the steps that differ and any sections that were not value-compared.

## 7. Publish to Jira (only if the QA chose it)

1. Run `run.py jira <run folder>` and show the QA the comment text.
2. Wait for the QA to confirm. Never post without it.
3. Post it with the Atlassian MCP `addOrEditJiraIssueComment` (markdown).
4. Attach the zip with `uploadAttachmentToJiraIssue` (two phases: call with `filePath` to get an upload command, run it, then call again with the `fileId`). If the attach fails, tell the QA where the zip is.

## 8. PowerPoint (only if the QA chose it)

Use the `anthropic-skills:pptx` skill to build `report.pptx` in the run folder from `results.json`: one summary slide with the verdict counts, then one slide per step that is not MATCH, with the platform screenshots side by side and the differences listed. Do not add a Python dependency for this.
