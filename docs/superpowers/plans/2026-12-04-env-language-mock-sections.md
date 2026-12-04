# Environment, language, mweb, mocked data and section screenshots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every run starts by asking for one environment, switches iOS, Android and web to it, runs in Bahasa Indonesia, caps scrolling at 5 loads, optionally mocks the PDP recommendation data through T-raffic, and reports per-section screenshots.

**Architecture:** Hybrid (approach C in the spec). Taps, screenshots and judgement stay in `SKILL.md`. Exact logic moves into small modules under `scripts/adit_parity/` (`environments`, `sections`, `mocks`, build-version readers, section-aware `results`) exposed as `run.py` subcommands. Data lives in `defaults/environments.json` and `mocks/`.

**Tech Stack:** Python 3 standard library only, `unittest`, `xcrun simctl`, `adb`, T-raffic MCP (optional, driven by the agent).

**Spec:** `docs/superpowers/specs/2026-12-04-env-language-mock-sections-design.md` (builds on `2026-11-16-adit-qa-feature-parity-design.md`)

## Global Constraints

- Python 3 standard library only. No pip installs. Tests run with `python3 -m unittest discover -s tests`; the suite is green (94 tests) before Task 1.
- Environment names are exactly `production`, `preprod`, `uatb`. Web URLs: `https://blibli.com/`, `https://wwwpreprod.gdn-app.com/`, `https://wwwuatb.gdn-app.com/`.
- iOS environment switch: exactly 3 taps on the Blibli logo on About Blibli opens the sheet (labels `PROD`, `PRE PROD`, `UAT B`). Android: 10 taps, then passphrase modal, then labels `Production`, `Pre-Prod`, `QA` (QA = uatb). Passphrases (`iosAngeles`, `seahawks`) live only in `defaults/environments.json`, never in `SKILL.md`, `results.json` or reports.
- Scroll and pagination cap: 5 loads (`pages_loaded` counts the initial page, maximum 5).
- Verdicts stay `MATCH`, `DIFF`, `MISSING`, `BLOCKED`, `N/A`. No new verdict.
- Language default `id` (Bahasa Indonesia) on all platforms. Web runs as mweb: viewport 375x812 plus a mobile user agent.
- T-raffic is optional. Scripts never read or store its API token. `config.json` secrets check (password, token, secret, ...) must keep rejecting such keys.
- Shot names: `report/shots/<step id>-<section id>-<platform>.png`; extra pages of an infinite-scroll section `report/shots/<step id>-<section id>-p<N>-<platform>.png`, `N` from 2.
- Old `results.json` files (no sections, no new run fields) must keep producing the same verdicts and reports.
- Commit messages end with `Co-Authored-By: Claude <noreply@anthropic.com>`.

## Review Focus

1. Unknown or mistyped environment (`UATB`, `staging`). Expect: case-insensitive match; otherwise a one-line error listing the valid names, no traceback. (Task 1)
2. Config overrides only one field of one environment. Expect: every other default is kept. (Task 1)
3. `pages_loaded` is 6, 0 or not an integer. Expect: `finalize` refuses with an error naming step, platform and section. (Task 2)
4. A section marked not value-compared carries a `values` diff. Expect: it does not make the step `DIFF`; other diffs still do. (Task 2)
5. A platform result lists a section id the step never confirmed, or omits a confirmed one. Expect: extra ids ignored, omitted ones make the step `BLOCKED`, no crash. (Task 2)
6. The other platform has two headings with the same text, or a different count of headings. Expect: each heading is used at most once, no position guess when counts differ. (Task 3)
7. Unknown mock name, or the body file is missing. Expect: one-line error, no traceback. (Task 5)

---

### Task 1: Environment defaults and resolver

**Files:**
- Create: `defaults/environments.json`, `scripts/adit_parity/environments.py`, `tests/test_environments.py`
- Modify: `scripts/adit_parity/cli.py` (new `env` subcommand, `--env` on `preflight`, catch `UnknownEnvironment`)

**Interfaces:**
- Produces: `environments.UnknownEnvironment(Exception)`; `environments.resolve(name: str, overrides: dict | None = None, defaults_path: str | None = None) -> dict`; `environments.apply_to_config(cfg: dict, name: str) -> dict` (returns a copy with `cfg["environment"] = name` and `cfg["web"]["url"] = resolved web_url`, using `cfg.get("environments")` as overrides).
- Resolved shape: `{"name", "web_url", "traffic_hosts": [...], "requires_confirmation": bool, "ios": {"label", "taps", "passphrase"}, "android": {"label", "taps", "passphrase"}}`.
- CLI: `run.py env <name> [--config config.json]` prints the resolved dict as JSON; a missing config file means no overrides. `run.py preflight --env <name>` applies `apply_to_config` before `run_preflight`.

- [ ] **Step 1: Write `tests/test_environments.py`** (failing first)
  - `test_resolve_uatb_defaults`: `resolve("uatb")` has `web_url == "https://wwwuatb.gdn-app.com/"`, `ios["label"] == "UAT B"`, `ios["taps"] == 3`, `android["label"] == "QA"`, `android["taps"] == 10`, `requires_confirmation is False`.
  - `test_production_requires_confirmation`: `resolve("production")["requires_confirmation"] is True`, `web_url == "https://blibli.com/"`, `"www.blibli.com" in traffic_hosts`.
  - `test_preprod_labels`: `ios["label"] == "PRE PROD"`, `android["label"] == "Pre-Prod"`, `"wwwpreprod.gdn-app.com" in traffic_hosts`.
  - `test_case_insensitive`: `resolve("UATB")["name"] == "uatb"`.
  - `test_unknown_lists_valid_names`: `resolve("staging")` raises `UnknownEnvironment`; message contains `production`, `preprod`, `uatb`.
  - `test_override_merges_one_field`: `resolve("uatb", {"uatb": {"ios": {"label": "UAT-B"}}})` has `ios["label"] == "UAT-B"` and `ios["taps"] == 3`, `android["label"] == "QA"`.
  - `test_apply_to_config_sets_web_url_and_environment`: input `{"web": {"viewport": "375x812"}}` gives `web.url == "https://wwwpreprod.gdn-app.com/"`, `web.viewport` kept, `environment == "preprod"`; the input dict is not mutated.
  - `test_override_with_passphrase_key_loads`: a `config.json` containing `{"environments": {"uatb": {"android": {"passphrase": "x"}}}}` passes `config.load_config`.
  - `test_cli_env_prints_json`: `cli.main(["env", "uatb", "--config", "/nonexistent.json"])` returns 0 and prints JSON with `name == "uatb"`; `cli.main(["env", "nope"])` returns 2.

- [ ] **Step 2: Run** `python3 -m unittest tests.test_environments -v`. Expect: ImportError / FAIL.

- [ ] **Step 3: Create `defaults/environments.json`** with the three environments. `traffic_hosts`: production `["www.blibli.com"]`; preprod `["wwwpreprod.gdn-app.com", "bwa-preprod-gcp.gdn-app.com"]`; uatb `["wwwuatb.gdn-app.com"]` (the uatb analytics host was not observed; Task 8 checks it). Top-level `"mobile": {"ios": {"taps": 3, "passphrase": "iosAngeles"}, "android": {"taps": 10, "passphrase": "seahawks"}}`; per environment `ios.label` and `android.label` from Global Constraints. `resolve` merges `mobile` defaults into each platform dict, then the overrides (deep merge, dicts only).

- [ ] **Step 4: Implement `environments.py` and the CLI wiring** per Interfaces. Resolve the defaults path relative to the package (`<repo>/defaults/environments.json`).

- [ ] **Step 5: Run** the full suite `python3 -m unittest discover -s tests`. Expect: OK.

- [ ] **Step 6: Commit** `feat: environment defaults and resolver`.

---

### Task 2: Section-aware results and the 5-load cap

**Files:**
- Modify: `scripts/adit_parity/results.py`, `scripts/adit_parity/cli.py` (catch `results.ResultsError`), `tests/helpers.py`, `tests/test_results.py`

**Interfaces:**
- Produces: `results.MAX_PAGES = 5`; `results.ResultsError(Exception)`; `results.sections_of(step: dict) -> list[dict]` (the step's confirmed `sections`, `[]` if none); `results.not_value_compared(data: dict) -> list[tuple[str, str]]` (`(step id, section name)` for every confirmed section that any platform recorded with `value_compared: false`); `compute_verdict` and `finalize` extended; `finalize` raises `ResultsError` for a bad `pages_loaded`.
- Data shape (from spec "Calls made after the builder check"): `step["sections"] = [{"id", "name"}]`; per platform `result["sections"] = [{"id", "heading", "status": "done"|"not_reached", "shot", "notes", "observed", "value_compared": bool (default true), "pages_loaded": int (optional), "page_shots": [str] (optional)}]`; a `diffs` entry may carry `"section": "<id>"`.
- Consumes (test helper to add in `tests/helpers.py`): `mk_section(sid, status="done", shot=None, value_compared=True, pages_loaded=None) -> dict` where `shot` defaults to `report/shots/S1-<sid>-x.png` for `done`; `mk_sectioned_step(applies, per_platform_sections: dict[str, list[dict]], step_sections: list[str], diffs=(), step_id="S1") -> dict` (platform `status` `done`, no step-level `shot`).

- [ ] **Step 1: Add helpers and failing tests** in `tests/test_results.py`:
  - `test_sectioned_match_needs_no_step_shot`: two platforms, sections `["a", "b"]` all done with shots, no diffs → `MATCH`.
  - `test_section_without_shot_is_blocked`: a `done` section with `shot` empty → `BLOCKED`.
  - `test_section_not_reached_is_missing`: android section `b` `not_reached` → `MISSING`.
  - `test_omitted_confirmed_section_is_blocked`: android records only `a` → `BLOCKED`.
  - `test_unconfirmed_extra_section_ignored`: android also records `zzz` → still `MATCH`.
  - `test_not_value_compared_values_diff_ignored`: section `b` has `value_compared: False` on ios, diff `{"aspect": "values", "section": "b", "allowed": False}` → `MATCH`; the same diff with `"aspect": "wording"` → `DIFF`; a `values` diff for a section that is value-compared → `DIFF`.
  - `test_old_step_without_sections_unchanged`: existing `mk_step` cases still pass (they are the regression tests).
  - `test_not_value_compared_lists_pairs`: returns `[("S1", "Recommendations")]` for a run where one platform marks it so.
  - `test_finalize_rejects_pages_loaded`: values `6`, `0`, `"3"` each raise `ResultsError`; the message contains the step id, platform and section id. `5` and `1` pass; absent passes.

- [ ] **Step 2: Run** `python3 -m unittest tests.test_results -v`. Expect: new tests FAIL.

- [ ] **Step 3: Implement** in `results.py`. Verdict order stays BLOCKED > MISSING > DIFF > MATCH. For a step with `sections`, the step-level `shot` check is replaced by: every confirmed section id must have an entry on every applicable platform that is `done` or `not_reached`, and every `done` entry must have a `shot`. Any `not_reached` section makes the step MISSING (after the BLOCKED checks). In the diff loop skip diffs whose `aspect == "values"` and whose `section` is not value-compared on any platform.

- [ ] **Step 4: Run** the full suite. Expect: OK.

- [ ] **Step 5: Commit** `feat: section-aware verdicts and 5-load cap`.

---

### Task 3: Section matching across platforms

**Files:**
- Create: `scripts/adit_parity/sections.py`, `tests/test_sections.py`
- Modify: `scripts/adit_parity/cli.py` (new `match-sections` subcommand)

**Interfaces:**
- Produces: `sections.match_sections(confirmed: list[dict], found: list[str]) -> dict[str, int | None]`. `confirmed` is `[{"id", "name"}]`; `found` is the headings seen on this platform in page order; the result maps each section id to an index into `found`, or `None`.
- CLI: `run.py match-sections '<confirmed json>' '<found json>'` prints the dict as JSON.

- [ ] **Step 1: Write `tests/test_sections.py`** (failing first):
  - `test_exact_match_ignores_case_and_punctuation`: `[{"id":"specs","name":"Full Specification"}]` vs `["Reviews", "full specification!"]` → `{"specs": 1}`.
  - `test_position_fallback_when_language_differs`: confirmed names `["Vouchers", "Reviews"]`, found `["Voucher", "Ulasan"]`; nothing matches exactly and the counts are equal, so pair by order: `{"vouchers": 0, "reviews": 1}`.
  - `test_no_position_guess_when_counts_differ`: confirmed 2 unmatched, found 3 unmatched → both `None`.
  - `test_each_heading_used_once`: found `["Ulasan", "Ulasan"]`, confirmed `["Ulasan", "Reviews"]` → `{"ulasan": 0, "reviews": 1}`.
  - `test_exact_matches_do_not_shift_fallback`: confirmed ids `a`, `b`, `c` named `["A", "B", "C"]`, found `["X", "b", "Y"]`. `b` matches exactly (index 1); the remaining two confirmed and two unused headings pair in order: `{"a": 0, "b": 1, "c": 2}`.
  - `test_empty_inputs`: `match_sections([], [])` → `{}`; confirmed with empty found → all `None`.
  - `test_cli_match_sections_prints_json`.

- [ ] **Step 2: Run** `python3 -m unittest tests.test_sections -v`. Expect: FAIL.

- [ ] **Step 3: Implement.** Normalize = casefold, drop non-alphanumeric characters, collapse whitespace. Pass 1 exact normalized equality, first unused heading. Pass 2: if the number of unmatched confirmed sections equals the number of unused headings, pair them in order; otherwise leave `None`.

- [ ] **Step 4: Run** the full suite. Expect: OK.

- [ ] **Step 5: Commit** `feat: match sections across platforms`.

---

### Task 4: Renderers show sections, environment, language and builds

**Files:**
- Modify: `scripts/adit_parity/render_md.py`, `render_html.py`, `render_jira.py`, `tests/test_render_md.py`, `test_render_html.py`, `test_render_jira.py`, `tests/helpers.py` (add `sectioned_results()` sample)

**Interfaces:**
- Consumes: `results.sections_of`, `results.not_value_compared`, the section data shape from Task 2.
- Run header (all three): `Environment: <run.environment> · Language: <run.language>` and, when `platforms.<p>.build_version` exists, a line `Builds: ios 15.1.0 (151006), android 15.1.0 (151010)`. Each string in `run.warnings` is listed as a bullet under `Warnings:`. Missing fields print `-` or are skipped; old results render as before.
- Markdown: for a step with sections, one `### <section name>` sub-heading per section and the same Platform / Status / Observed / Screenshot table, with `page_shots` as extra images. A section marked `value_compared: false` on any platform gets the line `Not value-compared: <reason>` where the reason is its `notes` or `"infinite scroll without a mock"`. A step without sections renders exactly as today.
- HTML: same structure, section columns side by side, a `not value-compared` badge. All text goes through the existing escaping.
- Jira: after the counts, a line `Not value-compared: S1 Recommendations; ...` when `not_value_compared(data)` is non-empty.

- [ ] **Step 1: Add `helpers.sectioned_results()`** returning a finalized two-platform run with one sectioned step (one section `value_compared: False`, one with `page_shots`), `run.language == "id"`, `run.warnings == ["Language not confirmed on web"]`, builds for both platforms.

- [ ] **Step 2: Write failing tests** per renderer: header contains `Language: id` and the `Builds:` line; section headings appear; the not-value-compared line or badge appears; the warning appears; a `<script>` in a section heading is escaped in HTML and `|` is escaped in markdown; the existing sample (`helpers.sample_results()`) output is unchanged (existing tests stay as the regression guard); the Jira text contains `Not value-compared:` only for the sectioned sample.

- [ ] **Step 3: Run** the three test files. Expect: new tests FAIL.

- [ ] **Step 4: Implement** in the three renderers, reusing `results.sections_of` so the logic lives once.

- [ ] **Step 5: Run** the full suite. Expect: OK.

- [ ] **Step 6: Commit** `feat: render sections, environment, language and builds`.

---

### Task 5: Mock pack and `mock-prepare`

**Files:**
- Create: `mocks/pdp-recommendations.json`, `mocks/mocks.json`, `scripts/adit_parity/mocks.py`, `tests/test_mocks.py`
- Modify: `scripts/adit_parity/cli.py` (new `mock-prepare` subcommand; catch `mocks.MockError`)

**Interfaces:**
- Consumes: `environments.resolve`.
- Produces: `mocks.MockError(Exception)`; `mocks.prepare(name: str, env_name: str, dest_dir: str | None = None, overrides: dict | None = None) -> dict` returning `{"body_path": str, "url_regex": str, "method": "POST", "status": 200, "content_type": "application/json", "ssl_hosts": [...], "source": str}`. `dest_dir` defaults to `~/.t-raffic/map-local` (T-raffic only serves bodies from there or `~/.t-raffic/mcp/map-local-bodies`). `url_regex` is `https://<first traffic host>/backend/brs-api/recommendations` with dots escaped (`re.escape` on the host and path).
- CLI: `run.py mock-prepare <name> --env <env> [--dest DIR] [--config config.json]` prints that dict as JSON.

- [ ] **Step 1: Copy the body.** `cp ~/.t-raffic/mcp/map-local-bodies/parity-pdp-recs.json mocks/pdp-recommendations.json` (46,298 bytes, 10 items, anonymous production data, taken 2026-12-04). It is production product data (names, prices, image URLs); this is intended. `mocks/mocks.json` holds `{"pdp-recommendations": {"body": "pdp-recommendations.json", "method": "POST", "path": "/backend/brs-api/recommendations", "status": 200, "placement": "recs_product_page_campaign", "source": "Anonymous production recommendation call for a real product, first 10 of 24 items, 2026-12-04"}}`.

- [ ] **Step 2: Write `tests/test_mocks.py`** (failing first), using a temp `dest_dir`:
  - `test_prepare_copies_body_bytes`: the file at `body_path` equals `mocks/pdp-recommendations.json`; it parses as JSON with `len(data["data"]["content"]) == 10`.
  - `test_url_regex_matches_environment_host`: for `preprod`, `re.fullmatch(url_regex, "https://wwwpreprod.gdn-app.com/backend/brs-api/recommendations")` matches and `"https://wwwpreprodXgdn-app.com/..."` does not; for `production` the host is `www.blibli.com`.
  - `test_ssl_hosts_from_environment`: preprod returns both preprod hosts.
  - `test_unknown_mock_raises_one_line`: `prepare("nope", "preprod", tmp)` raises `MockError`; same for a missing body file (point `mocks.json` at a missing file via a temp copy).
  - `test_cli_mock_prepare_prints_json`.

- [ ] **Step 3: Run** `python3 -m unittest tests.test_mocks -v`. Expect: FAIL.

- [ ] **Step 4: Implement** `mocks.py` and the CLI wiring. Never read T-raffic's token or call its API; the agent creates the rule from this output.

- [ ] **Step 5: Run** the full suite. Expect: OK.

- [ ] **Step 6: Commit** `feat: PDP recommendation mock pack`.

---

### Task 6: Build version readers

**Files:**
- Modify: `scripts/adit_parity/ios.py`, `scripts/adit_parity/android.py`, `scripts/adit_parity/cli.py` (new `version ios|android` subcommand), `tests/test_devices.py` or a new `tests/test_versions.py`

**Interfaces:**
- Produces: `ios.parse_app_version(text: str, bundle_id: str) -> dict`, `ios.app_version(udid: str, bundle_id: str, run=runner.run) -> dict`; `android.parse_app_version(text: str) -> dict`, `android.app_version(serial: str, package: str, run=runner.run) -> dict`. All return `{"build_version": str, "build_number": str}` or raise `runner.CommandError` when the app is not installed.
- CLI: `run.py version ios|android --config config.json` prints the dict as JSON (bundle id and package from config `ios.bundle_id` / `android.package`).
- Source formats: iOS `xcrun simctl listapps <udid>` prints one block per app, e.g. `"com.apple.Bridge" = { ... CFBundleIdentifier = "com.apple.Bridge"; CFBundleShortVersionString = "1.0"; CFBundleVersion = "1.0"; ... }`; values may be quoted or bare (`CFBundleVersion = 1;`). Android `adb -s <serial> shell dumpsys package <package>` has `versionCode=151010 minSdk=...` and `versionName=15.1.0`.

- [ ] **Step 1: Write failing tests** with captured text fixtures inline: iOS fixture with two app blocks (one bare `CFBundleVersion = 151006;`, one quoted) → the requested bundle id returns `{"build_version": "15.1.0", "build_number": "151006"}` and the other app's values are not mixed in; unknown bundle id raises `CommandError`. Android fixture → `{"build_version": "15.1.0", "build_number": "151010"}`; missing fields raise `CommandError`. CLI `version --help` exits 0.

- [ ] **Step 2: Run** the new tests. Expect: FAIL.

- [ ] **Step 3: Implement** with regexes on the block of the requested bundle id; `app_version` calls `run` with the commands above.

- [ ] **Step 4: Run** the full suite. Expect: OK.

- [ ] **Step 5: Commit** `feat: read app build version from the device`.

---

### Task 7: SKILL.md, README, example config

**Files:**
- Modify: `SKILL.md`, `README.md`, `config.example.json`, `tests/test_skill.py`, `tests/test_config.py`

**Interfaces:**
- Consumes: every `run.py` subcommand from Tasks 1, 3, 5, 6; the `results.json` shapes from Tasks 2 and 4.

- [ ] **Step 1: Write failing tests.**
  - `test_skill.py::test_documents_new_flow`: `SKILL.md` contains each of `run.py env`, `run.py match-sections`, `run.py mock-prepare`, `run.py version`, `3 taps`, `10 taps`, `mobile user agent`, `pages_loaded`, `not value-compared`.
  - `test_skill.py::test_passphrases_only_in_defaults`: neither `iosAngeles` nor `seahawks` appears in `SKILL.md`, `README.md` or `config.example.json`; both appear in `defaults/environments.json`.
  - `test_config.py::test_example_config_mweb_and_language`: example config loads; `cfg["language"] == "id"`; `cfg["web"]["viewport"] == "375x812"`; `"Mobile" in cfg["web"]["user_agent"]`.

- [ ] **Step 2: Run** them. Expect: FAIL.

- [ ] **Step 3: Update `config.example.json`**: add `"language": "id"`, `web.user_agent` (a Pixel 8 Chrome mobile UA string), remove `web.url` (the environment supplies it); keep `environment` as the last used value.

- [ ] **Step 4: Rewrite `SKILL.md`** (keep it an instruction file, no tutorial prose). Required changes, each as a numbered step or rule:
  - Rules: replace "Never type, store or read passwords" with "Never type, store or read sign-in passwords. The one exception is the environment passphrase, which `run.py env` returns and the skill types in the environment switch. Never write it to results or reports." Add: stop and ask before a purchase, payment, order or other irreversible step on production.
  - New step 0 (before intake): ask the QA which environment (production, preprod, uatb). Run `run.py env <name> --config config.json`. If `requires_confirmation`, warn and ask for one confirmation. Mention T-raffic is recommended and optional; check `get_proxy_status`.
  - Preflight uses `--env <name>`. Order of a run: environment question, intake, preflight, prepare, environment switch on mobile, language, login pause, steps.
  - Environment switch (mobile): Account tab, scroll to About Blibli, locate the Blibli logo, tap the logo the number of times from `run.py env` (iOS 3 taps: the sheet opens directly; Android 10 taps: passphrase modal, type the passphrase, then the list), choose the platform's label. If nothing opens, retry once, screenshot, then stop and ask the QA to switch by hand. After a switch handle first-run prompts with the most privacy-preserving option (decline data use and location). Confirm the environment: iOS reads "Current Environment" on the sheet; otherwise ask the QA, or read the host in T-raffic; if none confirms, stop. Record `environment_confirmed` and `environment_confirmed_by` (`traffic_host`, `qa`, `app`, `none`) per platform. Web: open the environment's `web_url`.
  - Language: mobile Account, gear, language, Bahasa Indonesia; web only verify the page texts are Indonesian. Add problems to `run.warnings`.
  - Web is mweb: emulate with chrome-devtools `emulate` using the config's viewport and user agent.
  - Sections: propose the section list from headings on the first platform, QA confirms once together with the steps, write it into `flow.json` as `sections: [{id, name}]` (`id` a lowercase ASCII slug). On other platforms use `run.py match-sections`. One viewport screenshot per section after scrolling its heading into view; subpages are their own sections; shot names from Global Constraints. Record per-section fields from the Task 2 shape.
  - Cap: never scroll or paginate beyond 5 loads; record `pages_loaded` (max 5) and `page_shots`.
  - Mock (only when T-raffic is reachable): `run.py mock-prepare pdp-recommendations --env <name>`; create the Map Local rule with the printed `url_regex` and `body_path` via T-raffic `create_map_local_rule`; add `ssl_hosts` with `set_ssl_proxying_host`; the device proxy and CA steps are in the README. After opening the PDP on each platform, confirm a flow from that platform is served by the rule (`X-Traffic-Map-Local` header); record `run.mock = {requested, applied: {ios, android, web}}`. If not applied on every platform, mark the recommendation section `value_compared: false` everywhere. Without T-raffic mark infinite-scroll sections `value_compared: false` and say so. Delete the rule at the end of the run.
  - results.json example gains `run.environment`, `run.language`, `run.warnings`, `run.mock`, `platforms.<p>.build_version/build_number/environment_confirmed/environment_confirmed_by` (versions from `run.py version ios|android`), and one sectioned step.

- [ ] **Step 5: Update `README.md`**: environment question, recommend T-raffic (optional) with the per-platform setup from the spec's Constraints (Mac proxy and CA; iOS `xcrun simctl keychain <udid> add-root-cert <ca.pem>`; Android emulator `-http-proxy http://127.0.0.1:8899` and user-cert install needing a screen lock; SSL Proxying hosts), the `environments` config override, `language`, mweb, sections and the cap.

- [ ] **Step 6: Run** the full suite. Expect: OK.

- [ ] **Step 7: Commit** `docs: environment, language, mweb, mock and sections in SKILL and README`.

---

### Task 8: Manual verification and spec follow-ups (no new code unless a check fails)

**Files:**
- Modify: `docs/superpowers/specs/2026-12-04-env-language-mock-sections-design.md` ("Left to the builder" outcomes), `defaults/environments.json` only if a value is wrong, `README.md` for the web fallback.

- [ ] **Step 1: Switch to preprod on iOS simulator and Android emulator by following `SKILL.md`.** Pass: iOS sheet shows `Current Environment: Preprod`; Android traffic goes to `wwwpreprod.gdn-app.com` (T-raffic) or QA confirms.
- [ ] **Step 2: Open the uatb web URL in the chrome-devtools browser with `emulate` (375x812 + mobile UA).** Pass: page loads and shows Indonesian text. Record whether it goes through the T-raffic proxy and trusts its CA. If not, write the Mac Chrome (desktop UA) fallback or "no mock on web" into the README.
- [ ] **Step 3: With T-raffic on, run `mock-prepare` and apply the rule; open a PDP on all three platforms.** Pass: the same items and prices, `X-Traffic-Map-Local` seen per platform. Check which `traffic_hosts` uatb really needs and fix `defaults/environments.json` if a host is missing. Note whether `CP` works and whether the switch logs the user out.
- [ ] **Step 4: Repeat a short run with T-raffic off.** Pass: the run completes, the recommendation section is `value_compared: false`, the report shows the not-value-compared line.
- [ ] **Step 5: Record outcomes** in the design doc's "Left to the builder" list and commit `docs: record manual verification results`.
