# Design: environment, language, mweb, mocked data and section screenshots

Date: 2026-12-04
Status: draft for Adit's approval. Nothing is built.
Builds on: `2026-11-16-adit-qa-feature-parity-design.md`. Source conversation: `2026-12-04-brainstorm-notes.md`.

## Intent and why

QA uses this skill to run the same steps on iOS, Android and web and get a per-step parity verdict with evidence. Five problems make those runs unreliable or slow today:

1. "Web" is not tested as phone-sized web (mweb).
2. Platforms can show different languages, so wording differences are noise.
3. QA must switch environment on each platform by hand, and the platforms can end up on different environments (observed: the Android app was on production while the iOS app was on preprod).
4. Infinite-scroll sections (for example the recommendation block at the bottom of the product page) show different items on every platform, so values can never match. Scrolling also has no limit.
5. The skill takes one screenshot per step, so a long page is hard to review and nobody has defined how pages and subpages are captured.

The goal is that QA gives a ticket and an environment, and every platform runs on that environment, in Bahasa Indonesia, with comparable data and comparable screenshots.

## Goals

- Web runs as mweb: 375x812 viewport and a mobile user agent.
- Every platform runs in Bahasa Indonesia by default.
- The first question of every run is which environment to use (production, preprod, uatb). All platforms switch to it. One environment per run.
- Scrolling and pagination stop at 5 loads. Where possible, mock the data so all platforms show identical items.
- Each page is split into sections. One viewport screenshot per section per platform. Subpages are sections of their own.
- `results.json` records environment, language and build version per platform.

## Non-goals

- Comparing environments with each other. The report compares platforms.
- Full-page or stitched screenshots.
- Mocking every endpoint. Only the product page recommendation call is proven.
- Making T-raffic required.
- Switching language on web (no switch exists on the home page).
- Typing sign-in passwords. QA still signs in.

## Anti-goals

- A run that silently continues on an environment it could not confirm.
- A purchase or other irreversible action on production without an explicit stop.
- Committing the T-raffic API token or any sign-in credential.
- Showing a MATCH for sections that were not value-compared (infinite scroll without a mock).

## Constraints (facts found while testing)

- Repo today: `SKILL.md` (89 lines of agent instructions), `scripts/adit_parity/` (config, devices, ios, android, preflight, recording, results, render_md/html/jira, cli), `config.example.json` (one `environment` string used only as a label, one `web.url`). `config.py` rejects keys containing password, token, secret and similar words. `config.json` and `parity-runs/` are gitignored. Web currently runs through the chrome-devtools tools at 375x812 with no user agent change.
- Existing rule in `SKILL.md`: "Never type, store or read passwords." The environment passphrases are a deliberate, narrow exception (see Decisions).
- Web environment is chosen by URL only:
  - production `https://blibli.com/`
  - preprod `https://wwwpreprod.gdn-app.com/`
  - uatb `https://wwwuatb.gdn-app.com/`
- Mobile environment switch. iOS: Account tab, scroll down, About Blibli, tap the Blibli logo up to 10 times. Debug build: an environment bottom sheet appears. Non-debug build: a modal asks for a passphrase, type `iosAngeles`, tap OK, then the sheet appears. Android: same path, passphrase modal appears, type `seahawks`, then a "Select Environment" list. The Android list was observed to contain: Production, Pre-Prod, QA, CP, Disable BWA Batch, DLS Preview, Debug Config. There is no entry labelled uatb; the iOS list was not seen. See "Left to the builder".
- After choosing an environment the Android app restarts and shows its first-run prompts again: a data-consent dialog, an onboarding screen, a location prompt.
- Mobile language: Account tab, gear button top right, language section, Bahasa Indonesia. Web: page declares `lang="id-ID"` on production at 375x812; preprod and uatb were not checked.
- In the Android logo screen the logo is a clickable element with description "Blibli logo" (a fixed tap point also works). Tapping a tab by mistake changes the page, so locate the logo first.
- T-raffic (Mac app, MCP server at `http://127.0.0.1:8901/mcp`) proved that one Map Local rule on `POST /backend/brs-api/recommendations` served the same body to the iOS app, the Android app and Mac Chrome. Requirements per platform:
  - Mac: T-raffic system proxy on, its CA in the System keychain.
  - iOS simulator: inherits the Mac proxy. CA installed with `xcrun simctl keychain <udid> add-root-cert <ca.pem>`.
  - Android emulator: booted with `-http-proxy http://127.0.0.1:8899`. CA installed as a user certificate through Settings (needs a screen lock). The non-debug Blibli app accepted it.
  - The app's hosts must be on T-raffic's SSL Proxying list, otherwise HTTPS is a tunnel and cannot be rewritten: `wwwpreprod.gdn-app.com`, `bwa-preprod-gcp.gdn-app.com`, and the matching hosts for production and uatb.
  - All platforms must be on the same environment, because the rule matches one host.
- The PDP recommendation placement is `recs_product_page_campaign`. The rule matches every placement on that URL. The home page uses a different endpoint, `GET /backend/content-api/homepage-infinite-recommendations/TAB_1/v2/products?page=N&item_per_page=20`, which is not mocked; its `page` parameter is where the cap of 5 applies.
- Preprod returns an empty `content` list for the recommendation call. The populated shape (`data.content` is a flat list of product-like items with `productSku`, `name`, `currentPrice`, `imageUrl`, `redirectPath`, `pickupPointCode`, `merchantName`, `location`, `brand`) came from an anonymous production call for a real production product. The fixed body used in testing is 10 of its 24 items with `serverCurrentTime`, `position` and `cacheContext` fixed.
- Not working or untested: Chrome inside the Android emulator (mobile UA) stalled on the preprod product page. Mac Chrome worked but sends a desktop user agent. Whether the chrome-devtools browser used by the skill goes through the proxy and trusts the CA was not tested.

## Approaches

- A. Everything in `SKILL.md`. Smallest change, but the rules that must be exact (the cap, section matching, environment lookup) become prose the agent may not follow, and nothing is tested.
- B. Setup as scripts. Deterministic and testable, but the environment switch is a tap sequence that needs a screenshot after each tap. It would break whenever the Blibli UI changes.
- C. Hybrid (chosen by Adit). Taps, screenshots and judgement stay in `SKILL.md`. Exact logic moves into `scripts/adit_parity/`: environment resolution, the page cap, section matching, new `results.json` fields, and a mock pack. Costs a little more code than A, keeps the fragile UI work out of scripts.

## Design

### 1. Environment (first question of every run)

- New first step before intake: ask which environment. Resolve it through a new defaults file (name is the builder's call, suggested `defaults/environments.json`) holding, per environment: web URL, and per mobile platform the menu label to choose and the passphrase. `config.json` may override any value. The old `config.environment` string and `web.url` are replaced by the resolved values.
- Production: warn and ask QA to confirm once. During the run, stop and ask before any step that looks like a purchase, payment, order or other irreversible action.
- Web: open the environment URL. No other action.
- Mobile: run the logo-tap procedure in `SKILL.md`. The skill types the passphrase itself, so QA never sees the modal. After the choice, handle the first-run prompts with the most privacy-preserving options (reject data use, decline location), then confirm the environment (see Left to the builder).
- If the sheet or modal does not appear after 10 taps: retry once, take a screenshot, then stop and ask QA to switch by hand. Never continue on an unconfirmed environment. (Builder's call, not yet confirmed by Adit.)
- Order of a run: environment, language, login pause, steps. QA signs in after the switch because the switch may log out (unverified).
- The rule "never type, store or read passwords" in `SKILL.md` gets a one-line exception for the environment passphrases from the defaults file. Sign-in passwords stay with QA.

### 2. Language

- New config key `language`, default `id` (Bahasa Indonesia). Mobile: Account, gear, language, Bahasa Indonesia, performed before the login pause. Web: no action; the skill checks the page texts are Indonesian.
- If the language cannot be confirmed on a platform, record it as a warning in `results.json` and tell QA; do not mark wording diffs as real differences without noting it.

### 3. mweb

- Web steps run in the chrome-devtools browser emulating a phone: viewport 375x812 plus a mobile user agent (the chrome-devtools `emulate` tool). Update `config.example.json` (`web.viewport`, new `web.user_agent` or a device name) and the Web line in `SKILL.md` step 4. The builder must verify this browser routes through the proxy and trusts the T-raffic CA before relying on mocks for web.

### 4. Scroll cap and mocked data

- Cap: scrolling and pagination stop after 5 loads, on every platform, mocked or not. A section that keeps loading is recorded with `pages_loaded` (maximum 5). `results.finalize` rejects a value above 5.
- T-raffic is optional and recommended. `SKILL.md` and the README recommend it. At the start of a run the skill checks whether T-raffic is reachable (the MCP `get_proxy_status` tool). If yes, set it up and apply the mock. If not, continue without it.
- Without the mock, sections that are infinite scroll are marked "not value-compared" in the report and never produce MATCH on values.
- Mock pack in the repo (suggested `mocks/pdp-recommendations.json` plus a small rule definition with the URL regex per environment host). A helper copies the body to `~/.t-raffic/map-local/` and prints the path. The agent then creates the rule with the T-raffic MCP `create_map_local_rule`, adds the needed hosts with `set_ssl_proxying_host`, and at the end of the run disables or deletes the rule. The T-raffic API token is never read by scripts or stored.
- Device setup the agent performs when T-raffic is on: install the CA on the iOS simulator (`xcrun simctl keychain ... add-root-cert`), boot or restart the Android emulator with `-http-proxy`, install the CA as a user certificate on Android (manual Settings steps, needs a screen lock). These are documented in the README, because some require QA's confirmation on the device.
- The mock body contains production product data (names, prices, image URLs, links). Record its source and date in the pack.

### 5. Sections and screenshots

- A step may have sections. The skill proposes the section list for a page from the headings found on the first platform it runs; QA confirms or edits the list once (same moment as confirming the steps). Other platforms are matched by heading text, with position as a fallback when the language differs.
- One viewport screenshot per section per platform, taken after scrolling the heading into view. Subpages (vouchers sheet, full specification, review list) are sections of their own.
- Infinite-scroll sections get one screenshot per loaded page up to the cap.
- File names (proposed): `report/shots/<step id>-<section slug>-<platform>.png`.
- `results.json`: each platform result gains `sections: [{name, heading, shot, notes, pages_loaded?}]`. A step without sections keeps today's single `shot`. `results.compute_verdict` compares per section: a section missing on a platform is MISSING; a section without a screenshot is BLOCKED; value comparison is skipped for sections marked not value-compared. `render_md`, `render_html` and `render_jira` show sections side by side per step.
- `results.json` `run` also records `environment`, `language`, and `platforms.<p>` records `build_version` and `build_number` (iOS example 15.1.0 / 151006, Android 15.1.0 / 151010).

## Decisions

Adit decided:
- Hybrid approach.
- Environment is the first question; one environment per run; web by URL only.
- Passphrases typed by the skill; committed defaults file with `config.json` override; production needs one confirmation and a stop before irreversible steps.
- Bahasa Indonesia default for all platforms.
- mweb via phone viewport.
- Sections instead of full-page screenshots, section list proposed by the skill and confirmed by QA.
- T-raffic is optional but recommended.

Designer's calls (Adit has not confirmed): retry-once-then-stop on a failed logo-tap sequence; `results.json` fields for environment, language and build; the file name pattern; the first-run prompt handling; the defaults file name and location; removing the mock rule at the end of a run; first platform run is the one that proposes sections.

## Calls made after the builder check (designer's calls, not yet confirmed by Adit)

- Sections not value-compared. No new verdict is added. A section entry carries `value_compared: true|false`. The step verdict is computed from what can be compared; a step with a not-value-compared section can still be MATCH, but the report and Jira comment show a "not value-compared" badge on that section. This refines the anti-goal: a MATCH never claims that values matched for a section marked not value-compared.
- Observations per section. A platform result keeps `status` and a step-level `observed`; each `sections[]` entry has its own `observed`, `shot`, `notes`, `value_compared` and `pages_loaded`. A `diffs` entry gets an optional `section` (section id). The step-level `shot` is required only when the step has no sections; with sections, the step's evidence is its section shots.
- Section list in `flow.json`. A step has `sections: [{id, name}]`, where `id` is a stable slug used in file names. A section present on another platform but not found on the first is not "missing on the first"; it is recorded as an `elements` diff. A confirmed section that a platform does not have is `not_reached` for that section, which makes the step MISSING.
- Cap definition. `pages_loaded` counts the initial page, so the maximum is 5 pages. The agent enforces it while scrolling (SKILL.md); `finalize` rejects a recorded value above 5. No script tracks scrolling.
- Mock verification. The mock is "applied" on a platform only if, after opening the product page, T-raffic shows a flow from that platform's client marked as served by the Map Local rule (the `X-Traffic-Map-Local` response header or `servedBy: t-raffic`). `results.json` `run.mock` records `{requested, applied: {ios, android, web}}`. If the mock did not apply on every platform in the run, the recommendation section is `value_compared: false` on all of them.
- Environment confirmation. `run.environment` is the requested value; each platform records `environment_confirmed` and `environment_confirmed_by` (`traffic_host`, `qa`, or `none`). With T-raffic on, the host the app talks to confirms it. Without T-raffic, the skill asks QA to confirm what the app shows. If neither confirms, the run stops.
- Order. The question comes first; the mobile switch happens after `prepare` (it needs the installed, launched app); `preflight` checks the web URL resolved from the chosen environment.
- Build version and language. Build version and number are read from the device by a script (iOS `simctl listapps`, Android `dumpsys package`). Language problems are written to a `run.warnings` list.

## Left to the builder

- Environment label mapping. Android is resolved: the **QA** entry points the app at `wwwuatb.gdn-app.com` (checked on 2026-12-04 with T-raffic after choosing QA; `Pre-Prod` gives `wwwpreprod.gdn-app.com`, `Production` gives `www.blibli.com`). `CP` was not tested. iOS is resolved (checked 2026-12-04, simulator build 15.1.0 (151006)): on the About Blibli page, **exactly 3 taps** on the Blibli logo opened the environment bottom sheet directly, with no passphrase modal. Earlier tries with 5 and 10 taps (and 10 taps on the version text) opened nothing, so the count is exact, not "up to 10". The sheet shows "Current Environment: Preprod" and the entries `PROD`, `UAT B`, `PRE PROD`, `LOG TRACKER`, `Memory Tracker`, `TURN OFF LOG`, `App Config Value Checker`, `NetworkLens`. So QA = `UAT B`. The passphrase modal (`iosAngeles`) was not seen on this build; whether a non-debug build shows it is untested. Side effect to avoid: version-text taps turned on "Log console" in the app. The builder should treat the tap count as a per-build setting, re-check it when the app version changes, and read "Current Environment" after switching as the confirmation. Android still needs 10 taps.
- How to confirm the environment after the mobile switch. Options: the host the app talks to (needs T-raffic), a visible indicator in the app, or asking QA. Choose the simplest that works without T-raffic.
- Whether the switch logs the user out or resets onboarding, and where the login pause belongs.
- Section detection details per platform (headings from the UI dump on Android and web, from screenshots on iOS) and the heading match rule.
- Whether the chrome-devtools browser works with T-raffic and a mobile user agent. If not, document the Mac Chrome fallback (desktop user agent) or drop the mock for web.
- A populated recommendation body for uatb and production product pages if the production sample does not fit.
- Names and layout of the new files, CLI subcommands, test layout (follow `tests/`).

## Testing

- Unit tests: environment resolution with and without a config override, the 5-load limit in `finalize`, section matching by heading and by position, section-aware verdicts, the new `results.json` fields, the renderers, and the existing secrets check still rejecting password and token keys in `config.json`.
- Manual check on a simulator, an emulator and web: the environment switch lands on preprod on all three; the PDP recommendation section shows the same items and prices with the mock; and with T-raffic off, the run completes and marks the section not value-compared.

## Verification log (2026-12-04, after the build)

- iOS: choosing `UAT B` in the sheet shows "Please restart the app to continue". After terminate and launch the app is back at first-run onboarding, so the switch resets onboarding (the login pause still comes after it). Re-reading "Current Environment" after the restart was not done.
- Web: the chrome-devtools browser with `emulate` (375x812x3, mobile, touch, Pixel 8 user agent) loaded `https://wwwuatb.gdn-app.com/` with `lang="id-ID"`, and T-raffic recorded its flows (client "Google Chrome", mobile client, decrypted). So the mweb browser goes through the proxy and trusts the CA; a mock would apply on web. No Map Local rule was applied in this check.
- Not done in this pass: Android switch re-run, the full three-platform mock run, the T-raffic-off run, `CP` label, uatb analytics host, populated uatb/production bodies.
