# Parity Pilot (`adit-qa-feature-parity`)

One ticket in, a platform verdict out, with evidence.

A Claude Code skill for QA. Give it a Jira ticket, test cases or plain steps. It runs the same steps, in the same order, in the same environment with the same account, on iOS, Android and web. It then reports what matches, what does not, and what the evidence is, in one local page (`report/index.html`).

Two questions, answered by two skills that share one report:

1. **Is each platform correct?** (`skills/platform-correctness`) Each screen region on each platform is judged against the sources of truth: Figma, the API spec, important URLs and tickets. It says what does not match and which source says so. It never says why.
2. **Do the platforms match each other?** (`skills/platform-compare`) Uses the answers to question 1. If one platform is wrong, that platform is the difference. If all are wrong the same way, it is a shared defect, not a match. With no source of truth, platforms are compared with each other and the result is marked low confidence.

Every difference is sorted into **mapping** (a value shows in the wrong place or is missing), **UI** (same content, different size, gap, order or colour, measured in logical units) or **data** (the mock did not apply, so the screens cannot be judged). PM decisions on differences are kept, so the same difference is not raised twice.

## Architecture

![Parity Pilot architecture](docs/architecture.png)

- **Intake:** QA picks one environment first (`production`, `preprod` or `uatb`; `run.py env` resolves it). Jira ticket via the Atlassian MCP, or pasted steps. `pick-platforms` says which platforms the ticket touches. Pages are split into sections that QA confirms. Sources of truth go into `sources.json`. QA confirms and signs in themselves.
- **Preflight:** artifacts, devices, the web URL of the chosen environment, and a mock check per platform (the T-raffic mock from `run.py mock-prepare` is optional but recommended). A platform whose mock is off does not start. `markers.json` holds one unique marker value per API field.
- **Run:** every platform is switched to the environment and to Bahasa Indonesia, then the same steps run on iOS (simulator MCP + `simctl`), Android (`adb`) and mweb (chrome-devtools MCP, 375x812, mobile user agent). One screenshot per section per platform; scrolling stops at 5 loads. Helpers in `scripts/run.py` take screenshots and videos.
- **Evidence:** per step and platform, a UI-structure file and a traffic file (`run.py ingest`). The capture tool is not decided yet; `ingest` accepts a file in the documented shape.
- **Skill 1, correctness:** `analyze` finds mapping, data and UI differences with numbers. `correctness` judges each region against `sources.json`.
- **Skill 2, compare:** `compare` turns those results into one outcome per region, and applies `decisions.json`.
- **Report:** `report/index.html` is mandatory and built from `report-data.json`. `parity-runs/index.html` lists all runs. `report.md` and the zip are derived. Optional: Jira comment (after QA confirms) and a PPTX via the `anthropic-skills:pptx` skill.

Source: [docs/architecture.html](docs/architecture.html).

## Verdicts

| Where | Values |
|---|---|
| Per step (legacy flow) | `MATCH`, `DIFF`, `MISSING` (a platform cannot reach the step), `BLOCKED` (crash, tool failure, signed out, or the mock did not apply), `N/A` (fewer than two platforms) |
| Skill 1, per platform and region | `CORRECT`, `INCORRECT-UI`, `INCORRECT-MAPPING`, `UNVERIFIABLE` (no source, or sources disagree), `BLOCKED`, `N/A` |
| Skill 2, per region across platforms | `MATCH`, `PLATFORM DIFF`, `SHARED DEFECT`, `BLIND DIFF`, `BLIND MATCH` (no source: low confidence), `BLOCKED`, `N/A` |

## Install

```bash
gh repo clone gdncomm-aditya-h/blibli-platforms-checker ~/.claude/skills/adit-qa-feature-parity
cp ~/.claude/skills/adit-qa-feature-parity/config.example.json ./config.json
# optional: the two sub-skills, as their own commands
ln -s ~/.claude/skills/adit-qa-feature-parity/skills/platform-correctness ~/.claude/skills/adit-platform-correctness
ln -s ~/.claude/skills/adit-qa-feature-parity/skills/platform-compare ~/.claude/skills/adit-platform-compare
```

Needs Python 3 (standard library only), Xcode command line tools (`xcrun simctl`), `adb`, and Claude Code with an iOS simulator tool, the Atlassian MCP (for Jira) and the chrome-devtools tools (for web). The Figma MCP is used when a ticket has a Figma node.

Edit `config.json`: the app ids, where to find `.ipa`/`.app`/`.apk` files, the project paths and build commands, the viewport and mobile user agent for web (mweb), the language (`id`, Bahasa Indonesia), the simulator and device names (the web URL comes from the environment you pick), an optional `mock` check per platform (see [docs/mock-adapter.md](docs/mock-adapter.md)) and optional `tolerances`. Never put passwords in it; the loader refuses them.

## Use

In Claude Code, in the folder that holds `config.json`:

```
/adit-qa-feature-parity PROJ-123
```

0. Claude first asks which environment to use: `production`, `preprod` or `uatb`. It switches iOS, Android and web to it, so you do not switch platform by platform. Production asks for one confirmation. Environment names, menu labels and tap counts live in `defaults/environments.json`; override any value under `environments` in `config.json`. Every platform runs in Bahasa Indonesia, and web runs as mweb (375x812, mobile user agent).
1. Confirm the steps Claude extracted from the ticket, and pick the extras you want (PowerPoint, Jira comment). The HTML report is not optional.
2. Preflight checks the artifacts, devices, web URL and mock. Artifact priority: an existing `.ipa`/`.app`/`.apk`, else a build from the project path, else it asks you.
3. Sign in on each platform with the same test account, then tell Claude. It never types passwords.
4. Claude runs the steps on each platform and stores the captured evidence. Each page is split into sections (Claude proposes them, you confirm); there is one screenshot per section per platform, never a full-page capture. Scrolling and pagination stop at 5 loads.
5. For a check against Figma and the API spec, use `/adit-platform-correctness`, then `/adit-platform-compare`.
6. Open `report/index.html`. Decide on each difference in the Notes and decisions panel and export `decisions.json` into `parity-runs/`. Optionally post the summary to Jira (you confirm the text first).

## T-raffic (optional, recommended)

Infinite-scroll sections such as the product page recommendations show different items on every platform. With T-raffic running, Claude serves one fixed response (`mocks/pdp-recommendations.json`, 10 products from an anonymous production call) to all platforms, so the items and prices can be compared. Without T-raffic the run still works; those sections are marked "not value-compared" in the report.

Setup per platform when you use it (all platforms must be on the same environment):

- Mac: T-raffic system proxy on, its CA in the System keychain. Add the hosts printed by `run.py mock-prepare` to T-raffic's SSL Proxying list.
- iOS simulator: uses the Mac proxy. Install the CA: `xcrun simctl keychain <udid> add-root-cert <ca.pem>`.
- Android emulator: boot it with `-http-proxy http://127.0.0.1:8899`, then install the CA as a user certificate in Settings (needs a screen lock).
- Web: the chrome-devtools browser must go through the proxy and trust the CA. If it does not, mocks do not apply on web and the recommendation section is not value-compared.

## Output

```
parity-runs/
  index.html                  all runs, open differences, decision log
  decisions.json              PM decisions, exported from the report page
  <KEY>/<timestamp>/
    results.json              source of truth
    report-data.json          what the page, report.md and Jira text are built from
    report/index.html         the report: compare, region diagram, data, sources, notes, evidence
    report/shots/             one screenshot per platform per step
    report/video/             optional recordings
    report.md                 short summary, for agents and pasting
    markers.json  sources.json  preflight.json
    structure/  traffic/      captured evidence per platform and step
    <KEY>-<timestamp>.zip     for sharing
```

See [examples/sample-run](examples/sample-run) for a synthetic example (placeholder images, not a real run). A clickable layout mockup is in [docs/mockups/report-page-mockup.html](docs/mockups/report-page-mockup.html).

## Commands

`python3 scripts/run.py` has: `pick-platforms`, `env`, `preflight`, `prepare`, `version`, `mock-prepare`, `match-sections`, `markers`, `shot`, `record`, `android-dump`, `android-tap`, `ingest`, `analyze`, `correctness`, `compare`, `finalize`, `report`, `runs-index`, `jira`. Run any with `--help`.

## Docs

- [docs/schema/README.md](docs/schema/README.md): every file shape, units, verdicts, how decisions match.
- [docs/mock-adapter.md](docs/mock-adapter.md): the mock check and marker values.
- [docs/superpowers/plans/2026-12-02-parity-pilot-improvement-plan.md](docs/superpowers/plans/2026-12-02-parity-pilot-improvement-plan.md): the plan, and what is built.
- [docs/demo-script.md](docs/demo-script.md): a five-minute demo.

## Limits

- iOS simulator and Android emulator only. An `.ipa` must be a simulator build; a device build is skipped and the project is built instead.
- Android records at most 180 seconds per video file. Web evidence is screenshots only.
- Only vertical layout is compared (heights, widths, gaps, order, colour, font size). Horizontal offsets are not.
- Platform conventions (back button, pickers, status bar, keyboard, permission prompts) are listed in `defaults/allowed_differences.md` and do not change a verdict. Spacing, size or colour beyond the tolerance (1 unit by default) is a UI difference.
- Nothing captures UI structure or traffic yet. The checks run on files handed to `ingest`.
- The region cache (a ticket re-observes only the region it touches) is planned, not built.

## Status

- Unit tests: `python3 -m unittest discover -s tests`.
- Checked live: iOS screenshot and video on a booted simulator.
- Not yet checked live: the Android helpers, a full three-platform run, mock checks against a real mocker, and posting to Jira. Do a dry run before the demo.
