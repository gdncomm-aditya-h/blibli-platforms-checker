# Schemas

Shared definitions for Parity Pilot. Every track (dimock, interception, UI structure, cache, report) writes and reads these shapes. Machine-checkable parts live in `region.schema.json`.

## Units and names

- **Logical units only.** Android dp, iOS pt, CSS px. Never physical pixels. A record states its `unit`.
- **`name` is the cross-platform key.** The same thing on iOS, Android and web carries the same logical `name`, for example `promo.apply_button`. The platform-stable id (`accessibilityIdentifier`, resource id, `data-testid`) goes in `key`.
- An element without a stable `key` cannot be cached or paired reliably. Report it as `untagged`.

## Region

A named part of a screen, for example `promo` inside `checkout`.

| Field | Meaning |
|---|---|
| `name` | Logical region name, same on every platform |
| `platform` | `ios`, `android` or `web` |
| `key` | Platform-stable id of the region container |
| `unit` | `pt`, `dp` or `px` |
| `bounds` | `{x, y, w, h}` in `unit` |
| `elements` | Element names inside the region |
| `build`, `env`, `observed_at` | What the record was observed on |
| `fingerprint` | Optional hash of texts and sizes, used by the cache later |

## Element (in `structure/<platform>-<step>.json`)

```json
{"unit": "dp", "elements": [
  {"name": "promo.apply_button", "key": "promo_apply", "region": "promo",
   "text": "Apply", "bounds": {"x": 16, "y": 300, "w": 343, "h": 48},
   "style": {"color": "#0a84ff", "font_size": 16}}
]}
```

`text`, `style` and `key` are optional. `bounds` is required for size and gap checks.

## Traffic (in `traffic/<platform>-<step>.json`)

```json
{"requests": [{"method": "POST", "url": "/v2/cart/promo", "status": 200,
               "response": {"promo": {"discountAmount": "MK-disc-002"}}}]}
```

## Verdicts

Skill 1, per platform and region: `CORRECT`, `INCORRECT-UI`, `INCORRECT-MAPPING`, `UNVERIFIABLE`, `BLOCKED`, `N/A`.

Skill 2, across platforms: `MATCH`, `PLATFORM DIFF`, `SHARED DEFECT`, `BLIND DIFF`, `BLIND MATCH`, `BLOCKED`, `N/A`. The two `BLIND` outcomes mean no source of truth existed, so the result has low confidence.

Legacy step verdicts (`MATCH`, `DIFF`, `MISSING`, `BLOCKED`, `N/A`) are still produced for runs that only use the step-by-step flow. `MISSING` means a platform could not reach the step.

## Difference record (an entry in a step's `diffs`)

```json
{"aspect": "values", "class": "MAPPING", "detail": "...", "allowed": false,
 "signature": "promo|MAPPING|promo.discount", "evidence": {"marker": "MK-disc-002"}}
```

`class` is `MAPPING`, `UI` or `DATA`. `DATA` means the marker was not in the API response, so the mock did not apply: it is not a UI bug, and the step is `BLOCKED` until the data is fixed. An `allowed: true` set by hand on an auto entry stays when `analyze` runs again (matched by `signature`). Older entries without `class` stay valid. Entries written by `analyze` carry `"source": "auto"` and are replaced on every `analyze`; entries written by hand are kept. `signature` identifies the difference for PM decisions.

## results.json and report-data.json

- `results.json` has `schema_version` (2 now; a missing value means 1). Version 1 files still load.
- `report-data.json` is built from `results.json` by `run.py report`. The report page, `report.md` and the Jira comment are all built from it, so they cannot disagree.

## Evidence files and how they are used

| File (in the run folder) | Written by | Used for |
|---|---|---|
| `markers.json` | `run.py markers` | field -> unique marker value |
| `expected.json` | the QA or Claude, from the API spec | `{"promo.discountAmount": "promo.discount"}`: which element name should show each field |
| `structure/<platform>-<step>.json` | whoever captures the screen, stored with `run.py ingest structure` | sizes, gaps, order, colour, marker slots |
| `traffic/<platform>-<step>.json` | whoever captures the traffic, stored with `run.py ingest traffic` | proof the marker reached the app |

`run.py analyze <run folder>` reads them and writes, into each step of `results.json`: `diffs` (class `MAPPING`, `DATA` or `UI`), `mapping` (the rows of the Data panel) and `measures` (the sizes table). It is safe to run again.

Only vertical layout is compared (heights, widths, gaps, order, colour, font size); horizontal offsets are not. Element names must be unique within a structure file (use `cell.1`, `cell.2`). Traffic files keep only `method`, `url`, `status` and `response`: headers and tokens are dropped on ingest.

Units: pt, dp and px are treated as the same logical unit. Position is compared as the gap between neighbours, so one moved element is one difference. Tolerances default to 1 unit and can be set in `config.json`: `"tolerances": {"size": 1, "gap": 1}`.
