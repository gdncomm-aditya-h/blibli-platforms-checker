# Parity Pilot (`adit-qa-feature-parity`)

One ticket in, a platform-parity verdict out, with evidence.

A Claude Code skill for QA. Give it a Jira ticket, test cases or plain steps. It runs the same steps, in the same order, in the same environment with the same account, on iOS, Android and web. It then reports, per step, whether the platforms match, with a screenshot for every step.

Verdicts: `MATCH`, `DIFF` (wording, elements, order or values differ), `MISSING` (a platform cannot reach the step), `BLOCKED` (crash, tool failure or signed out). Steps that apply to fewer than two platforms are `N/A`.

## Architecture

![Parity Pilot architecture](docs/architecture.png)

One skill (`SKILL.md`) drives everything. It has no sub-skills; it calls tools:

- **Intake:** Jira ticket via the Atlassian MCP, or pasted steps. QA confirms the steps and signs in themselves.
- **Run:** the same steps on iOS (simulator MCP + `simctl`), Android (`adb`) and web (chrome-devtools MCP). Helpers in `scripts/run.py` take screenshots and videos.
- **Compare:** Claude records what it saw per step into `results.json`. `run.py report` computes verdicts.
- **Report:** `report.md`, `report/index.html`, zip. Optional: Jira comment (after QA confirms) and a PPTX via the `anthropic-skills:pptx` skill.

Source: [docs/architecture.html](docs/architecture.html).

## Install

```bash
gh repo clone gdncomm-aditya-h/blibli-platforms-checker ~/.claude/skills/adit-qa-feature-parity
cp ~/.claude/skills/adit-qa-feature-parity/config.example.json ./config.json
```

Needs Python 3 (standard library only), Xcode command line tools (`xcrun simctl`), `adb`, and Claude Code with an iOS simulator tool, the Atlassian MCP (for Jira) and the chrome-devtools tools (for web).

Edit `config.json`: the app ids, where to find `.ipa`/`.app`/`.apk` files, the project paths and build commands, the web URL, and the simulator and device names. Never put passwords in it; the loader refuses them.

## Use

In Claude Code, in the folder that holds `config.json`:

```
/adit-qa-feature-parity PROJ-123
```

1. Confirm the steps Claude extracted from the ticket, and pick the extras you want (HTML report, PowerPoint, Jira comment).
2. Preflight checks the artifacts, devices and web URL. Artifact priority: an existing `.ipa`/`.app`/`.apk`, else a build from the project path, else it asks you.
3. Sign in on each platform with the same test account, then tell Claude. It never types passwords.
4. Claude runs the steps on each platform, saves screenshots and optional videos, and compares.
5. Open `report/index.html`. Optionally post the summary to Jira (you confirm the text first).

## Output

```
parity-runs/<KEY>/<timestamp>/
  results.json          source of truth
  report.md             always written, easy for agents to read
  report/index.html     side-by-side matrix, open it in a browser
  report/shots/         one screenshot per platform per step
  report/video/         optional recordings
  <KEY>-<timestamp>.zip for sharing
```

See [examples/sample-run](examples/sample-run) for a synthetic example (placeholder images, not a real run).

## Commands

`python3 scripts/run.py` has: `preflight`, `prepare`, `shot`, `record`, `android-dump`, `android-tap`, `finalize`, `report`, `jira`. Run any with `--help`.

## Limits

- iOS simulator and Android emulator only. An `.ipa` must be a simulator build; a device build is skipped and the project is built instead.
- Android records at most 180 seconds per video file. Web evidence is screenshots only.
- Differences that are platform conventions (back button, pickers, status bar, keyboard, permission prompts) are listed in `defaults/allowed_differences.md` and do not change a verdict.

## Status

- Unit tests: `python3 -m unittest discover -s tests` (74 tests).
- Checked live: iOS screenshot and video on a booted simulator.
- Not yet checked live: the Android helpers, a full three-platform run, and posting to Jira. Do a dry run before the demo.

## Two skills, one report page

- `skills/platform-correctness`: judge each platform and screen region against Figma, the API spec and tickets (`sources.json`). Says what does not match and which source says so, never why.
- `skills/platform-compare`: use those results to say `MATCH`, `PLATFORM DIFF`, `SHARED DEFECT` or `BLIND` (no source, low confidence), and record PM decisions in `decisions.json`.
- `report/index.html` is mandatory for every run, and `parity-runs/index.html` lists all runs. Data shapes: `docs/schema/README.md`. Mock boundary: `docs/mock-adapter.md`. Plan: `docs/superpowers/plans/2026-12-02-parity-pilot-improvement-plan.md`. Layout mockup: `docs/mockups/report-page-mockup.html`.
