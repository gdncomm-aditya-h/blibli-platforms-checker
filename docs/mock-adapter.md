# Mock boundary

The repo works with any mocker. It asks two things of it.

## 1. Is the mock active?

Give a command per platform in `config.json`. It runs without a shell (a list of strings). Exit code 0 means the mock is active on that platform.

```json
"mock": {"check": {
  "ios": ["mockctl", "status", "--platform", "ios"],
  "android": ["mockctl", "status", "--platform", "android"],
  "web": ["mockctl", "status", "--platform", "web"]
}}
```

- `preflight` runs every check. A platform whose mock is **off** is not ready, and the run does not start. This stops a data difference from showing up as a UI difference.
- A platform with no check is reported as `not configured`. The run may start, and the report says the data may differ between platforms.
- No `mock` section at all: nothing is checked and the table has no mock column.

Run `preflight --run-dir <run folder>`. It saves `preflight.json`, and `report` copies the mock status into `run.mock` for the Summary panel. A check that takes longer than 15 seconds, or a command that is not installed, counts as not active and the reason is printed.

## 2. Unique marker values

```bash
python3 scripts/run.py markers <run folder> --fields promo.code promo.discountAmount promo.label
```

This writes `<run folder>/markers.json`:

```json
{"promo.code": "MK-promo-code-<hash>", "promo.discountAmount": "MK-promo-discountamount-<hash>", "promo.label": "MK-promo-label-<hash>"}
```

The suffix comes from the field name, so adding a field later never changes the markers of the others. Markers are strings: use them for string fields only. A number field cannot hold one.

Give these values to the mocker as the response values for those fields. Every value is unique, so if one shows in a different UI slot than the API field says, that is a mapping bug and it can be proved. Phase 2 reads the same file.

## Until a mocker is ready

Compare the recorded API responses per platform first (`traffic/<platform>-<step>.json`). A difference in the data is a **data difference**, not a UI difference.
