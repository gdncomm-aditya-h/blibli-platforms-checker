---
name: adit-platform-correctness
description: Check that one feature is correct on each platform (iOS, Android, web) against the sources of truth (Figma, API spec, important URLs and tickets). Use when QA gives a ticket and wants to know, per platform and per screen region, whether it matches the design and the API, with evidence. It says what does not match and which source says so; it never says why. Command /adit-platform-correctness <KEY>.
---

# adit-platform-correctness (Skill 1)

For each platform the ticket touches, judge each screen region against what the sources say is right. Cross-platform comparison is a separate step (`skills/platform-compare`). Helper scripts: `python3 <repo folder>/scripts/run.py <command>`. Data shapes: `docs/schema/README.md`.

## Rules

- Never type, store or read passwords. The QA signs in themselves.
- Say "does not match <source>". Never say why, never name a component, variant or design token.
- If sources disagree, stop and show the QA. Never pick one yourself.
- A region with no source is `UNVERIFIABLE`. Do not guess a source.
- Same environment and same account on every platform.

## 1. Pick the platforms

Write `ticket.json` (`title`, `description`, `labels`, `components`) and run `run.py pick-platforms ticket.json`. It returns the platforms, the reason and `confident`. Show it to the QA. If `confident` is false, ask the QA to confirm before going on.

## 2. Collect the sources

Write `<run folder>/sources.json`. Only include what the ticket gives you.

```json
{"regions": {"promo": {
  "figma":  {"node": "4821:77", "version": "v12", "elements": {"promo.apply_button": {"w": 343, "h": 48, "text": "Apply"}}},
  "api":    {"spec": "POST /v2/cart/promo", "version": "2026-11-20", "fields": {"promo.discountAmount": "promo.discount"}},
  "ticket": {"elements": {"promo.apply_button": {"text": "Apply"}}},
  "urls": ["https://..."], "tickets": ["IOS-123"]}}}
```

- Figma: read only the node the ticket names (Figma MCP `get_design_context`). Record its version and date.
- `elements` keys are the logical element names, the same on every platform.
- Sizes are in logical units (pt, dp, px).

## 3. Run, capture, judge

1. Prepare and run the flow as in the main skill (`adit-qa-feature-parity`, sections 2 to 4): preflight with `--run-dir`, the mock check, `run.py markers`, the screenshots.
2. For each step and platform, store the UI structure and the traffic: `run.py ingest structure|traffic <run folder> <platform> <step> <file>`.
3. `run.py correctness <run folder> --config config.json`. It writes `correctness` per step into `results.json`.
4. `run.py report <run folder> --runs-root parity-runs`. The report page shows the Region diagram and Sources panels.

## 4. Tell the QA

Per platform and region: the verdict (`CORRECT`, `INCORRECT-UI`, `INCORRECT-MAPPING`, `UNVERIFIABLE`, `BLOCKED`) and the findings. List conflicts and the regions that have no source. Open `report/index.html`.
