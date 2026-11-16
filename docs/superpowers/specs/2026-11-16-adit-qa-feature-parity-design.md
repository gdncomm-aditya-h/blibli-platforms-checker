# adit-qa-feature-parity: design

Status: draft for approval. Date: 2026-11-16. Owner: Adit. Context: office hack week.

## Intent and why

A QA checking one feature or flow on iOS, Android and web does it by hand, three times, and drift between the platforms (different wording, missing elements, different step order, different values) is easy to miss. `adit-qa-feature-parity` is a Claude Code skill. QA gives it a ticket, test cases or plain steps. It runs the same steps in the same order on each platform, in the same environment with the same account, and returns a platform-parity verdict with evidence.

Pitch: "One ticket in, a platform-parity verdict out, with evidence."

The goal is to win the hack week prize. A real QA must also be able to use it afterwards. The code lives in an internal GitHub repo with install steps, usage and an example output, so people can try it and the owner can present it.

## Goals

- One input (Jira ticket key, pasted test cases, or step list) becomes one platform-neutral list of steps with expected results.
- The same list runs on iOS (simulator), Android (emulator or device) and web (uatb page). iOS and Android get the depth; web is a light third column that opens the uatb page and follows the same steps.
- Every step on every platform has screenshot evidence. Each platform also gets a video where the platform supports it.
- Results are aligned per step and each step gets a verdict that says what differs and in which aspect: reached or not, wording, elements present, step order, values or state.
- Output: `report.md` is mandatory and written for agents to read. HTML report, PPTX and a Jira comment are optional extras that the skill offers at the start of the run.
- Preflight checks that the right artifact exists for each platform (.ipa/.app for iOS, .apk for Android). Artifact priority: (1) use an existing .ipa, .app or .apk (or another installable file) given by the QA or found in the configured locations; (2) if none exists, build from the project path on the machine; (3) only if there is no project path either, ask the QA.
- A demo that is reliable on stage, with a short script and a pre-recorded fallback.

## Non-goals

- Replacing regression suites such as Maestro or Appium, or generating replayable test scripts.
- Pixel-level visual diffing between platforms. Native UI always differs. The check is about flow, content and state.
- Testing Android and iOS physical devices. Simulator and emulator only.
- Syncing data between platforms. "Sync" means the same steps in the same order with the same environment and account, not data created on one platform appearing on another.
- Figma output and Word output. Figma is a stretch goal at most. Word is skipped because the HTML report prints to PDF.

## Anti-goals (failure even if it technically works)

- A "pass" without screenshot evidence. QA will not trust it.
- A report full of noise: flagging a native back button or a native picker as a diff. This is why an allowed-differences list exists.
- A demo that breaks live because a build is slow or an emulator is flaky.
- Becoming "yet another test runner". The value is the cross-platform comparison, not the driving.

## Constraints

- One week to build.
- The QA machine has the repos and receives the .apk and/or .ipa. Build tooling (Xcode, Android SDK) is present there.
- Environment is the uatb environment. One test account per run, which the QA signs in with themselves.
- Runs inside Claude Code using tools the user already has: iOS simulator control, `xcrun simctl`, `adb`, and a browser tool.
- Screenshots from uatb may contain internal data. Example output committed to the repo must be sanitized.

## Approaches considered

- A. Pure skill prompt. Claude drives everything with existing tools. Fastest to write, but runs are non-deterministic and flaky, and the demo is risky.
- B. Skill plus a few small scripts. Scripts do the mechanical parts identically every time (preflight, artifact discovery, install and launch, screenshot and video capture, report rendering). Claude does the reasoning (normalize the ticket into steps, drive the UI, judge each step, decide what counts as a diff). Stable demo, clear engineering story.
- C. Generate Maestro or Appium scripts and replay them. Deterministic replay, but needs per-platform selectors, is too heavy for a week, and overlaps existing tools.

Chosen: B (by the owner). Reason: reliability where it must be reliable, intelligence where it adds value.

## Design

### Flow

1. **Intake.** Input is a Jira key (read through the Jira MCP), pasted test cases, or steps. Claude produces the canonical flow: ordered steps, each with an id, a platform-neutral action and an expected result. The skill shows it and asks QA to confirm once. The skill also asks which extras to produce (HTML, PPTX, Jira comment).
2. **Preflight (script).** Reads config (environment, account, artifact paths, build commands, allowed differences). Per platform it checks: artifact present, device booted or bootable, web URL reachable, login state. It prints a table. Artifact resolution follows the priority in Goals: existing file, else build from the project path, else ask. After the apps and browser are open, the skill pauses once per platform until the QA has signed in, then continues.
3. **Build (script wrapper, only if needed).** iOS: `xcodebuild` for the simulator. Android: `gradle assembleDebug`. Commands come from config.
4. **Run.** One run per platform, in parallel through subagents. For each step Claude performs the action, a script captures the screenshot, and Claude records what it observed: visible text, key elements, values, whether the step was reached. Video: `simctl io recordVideo` on iOS, `adb shell screenrecord` on Android. Web uses screenshots only.
5. **Compare.** Observations are aligned by step id. Each step gets a verdict: MATCH, DIFF, MISSING (step not reachable on one platform) or BLOCKED (could not run, for example crash or login failure). A DIFF lists the aspects that differ. Differences that match the allowed-differences list are shown as allowed and do not change the verdict.
6. **Render (script).** `results.json` is the single source of truth. Scripts render `report.md`, then the optional HTML and PPTX from it, so formats cannot disagree.
7. **Publish (optional).** Jira comment: verdict table and key screenshots on the ticket, zip attached. The skill shows the comment and posts it only after the user confirms.

### Output layout

```
parity-runs/<KEY>/<timestamp>/
  results.json
  report.md
  report/index.html      relative paths, opened via file://
  report/shots/<platform>-<step>.png
  report/video/<platform>.mp4
  report.pptx            optional
  <KEY>-<timestamp>.zip  for sharing
```

HTML report content: summary banner (counts of MATCH, DIFF, MISSING, BLOCKED), then a step-by-step matrix with iOS, Android and web screenshots side by side per step, the differing aspects highlighted, and the videos embedded.

### results.json (shape)

Top level: `run` (ticket, environment, account label, start time), `platforms` (artifact, device, OS version per platform), `steps` (id, action, expected, per-platform result with status, observed, screenshot path, notes; overall verdict; list of diffs each with aspect and detail), `summary` (counts). Exact field names are the builder's call.

### Repo layout (internal GitHub)

`README.md` (what it is, install, how to use, example output), the skill folder with `SKILL.md`, `scripts/`, templates for the report, `config.example` (no secrets), and `examples/` with one sanitized example run.

## What is decided and what is a call

Decided with the owner: Approach B; MD mandatory, others optional; screenshots and evidence required; iOS and Android in depth, web light; Jira comment approved; "sync" means same steps, same order, same environment and account; skill name `adit-qa-feature-parity`; HTML report is a local folder opened through `file://`.

Calls made by the designer (not yet agreed, please check):

- Scripts are Python 3 using only the standard library, plus shell for `xcrun` and `adb`, so nothing needs installing.
- Web is driven through whichever browser tool is available in the session; evidence is screenshots, no video.
- QA confirms the canonical steps once before the run starts, with a flag to skip it for demos.
- The Jira comment is posted only after the user confirms the text.
- HTML report is on by default, PPTX off by default.
- Priorities: first the intake, run on both platforms plus web, `results.json`, `report.md`, HTML report and the demo. Second the Jira comment, the build wrapper and preflight polish. Last PPTX and Figma.

## Demo plan

- Command: `/adit-qa-feature-parity <KEY>`.
- Five minutes: run it against pre-built .ipa and .apk and the uatb page, show the platforms driving, open the HTML report, land on the red diff.
- The demo assumes a ready .ipa and .apk exist, so it needs no build. The demo flow should contain at least one diff that is known beforehand, so it is guaranteed to show; the builder picks the flow and the diff from the available builds.
- A pre-recorded run is the fallback if anything breaks live.
- Use a short flow of about six steps so the live run stays under two minutes.

## Left to the builder

Prompts for comparing observations, HTML styling, config file format, JSON field names, which flow to use for the demo, how PPTX is generated, and how Android device selection works when several devices are attached.

## Calls added after the builder check (designer's calls, please check)

- **Android driving.** No Android equivalent of the iOS simulator tool is assumed. A small script wraps `adb`: `uiautomator dump` gives the element tree (text, ids, bounds), `adb shell input tap` taps the centre of a chosen element's bounds, and `screencap` gives evidence. Claude reads the tree to decide what to tap and to record wording and elements present. Coordinate taps from screenshots are the fallback.
- **Generic tool, config holds the app.** Bundle id, package name, uatb URL, artifact paths and build commands live in config. The Blibli values are filled in for the demo, taken from the repos on the machine.
- **Login (decided with the owner).** The QA signs in once per platform and the skill continues after that. Login is not a flow step. The skill opens each app and the web page, asks the QA to sign in, waits for confirmation, checks the signed-in state, and returns BLOCKED for a platform that is still signed out. The skill never types, stores or reads passwords; there is no auto-login.
- **Parallel runs.** Parallelism is a preference, not a requirement. iOS, Android and web use different tools, so they should run in parallel through subagents. The first day spikes whether subagents can reach those tools. If not, runs go one after another, and the pre-recorded run covers the demo time budget.
- **Allowed differences.** A default list ships with the tool (native back button, system pickers, status bar, keyboard, permission prompts), written as plain-language rules that Claude applies. QA can add more in config.
- **Web.** Web runs in a mobile-sized viewport (375x812) by default so wording and layout compare sensibly. A canonical step may be tagged with the platforms it applies to; a step skipped by design (for example a push-permission prompt on web) is shown as not applicable and not as MISSING.
