# Brainstorm notes: five improvements to adit-qa-feature-parity (2026-12-04)

Status: brainstorm in progress, not a design yet. Nothing has been built. Resume the brainstorming skill from "Open questions".

## Requested improvements (from Adit)

1. Web must run as mweb (phone-sized web).
2. Language: QA tests in Bahasa Indonesia by default. All platforms must use it.
3. Easy environment setup so QA does not switch environments platform by platform: production, preprod, uatb.
4. Infinite scroll: cap scrolling and pagination at 5. Mock data so all platforms show identical data (for example the Blibli Recommendation System section at the bottom of the PDP). Different items in that section are expected without a mock.
5. Define how and where pages and subpages are screenshotted.

## Decisions so far

- Passphrases (environment switch only) are typed by the skill itself, so QA never sees the modal. They live in one defaults file in the repo (designer's call, not yet confirmed by Adit). This is a deliberate, narrow exception to the "never type passwords" rule. Sign-in passwords stay with the QA.
- Production: the skill warns and asks QA to confirm once. It also stops and asks before any step that looks like a purchase or other irreversible action.
- The very first question of every run is which environment to use, before intake.
- One environment per run. iOS, Android and web all switch to it. The report compares platforms with each other, not environments with each other.
- Web environment is chosen by URL only:
  - production: https://blibli.com/
  - preprod: https://wwwpreprod.gdn-app.com/
  - uatb: https://wwwuatb.gdn-app.com/
- Mobile environment switch, iOS: account tab, scroll down, about Blibli, tap the Blibli logo (version text) up to 10 times until one of two things happens. Debug build: an environment bottom sheet appears. Non-debug build: a modal asks for a passphrase, type `iosAngeles`, tap OK, then the environment bottom sheet appears. Pick the target environment.
- Mobile environment switch, Android: account tab, scroll down, about Blibli, tap the Blibli logo up to 10 times until a passphrase modal appears, type `seahawks`, then choose the target environment.
- Mobile language: account tab, gear button at top right, language section, choose Bahasa Indonesia.
- Web language: no step needed. Checked on production at 375x812: the page declares `lang="id-ID"` while the browser language was en-US, and no language switch was found on the home page. Preprod and uatb not checked. The skill should only verify the page is Indonesian.
- mweb: the built-in browser's 375x812 mobile preset also set a mobile user agent (Android, Pixel 8). Today `SKILL.md` only says to resize to 375x812 and the config has `web.viewport`.

- Screenshots (improvement 5), decided 2026-12-04: no full-page capture (too hard to evaluate). Split each page into sub-sections, one viewport screenshot per section per platform. Subpages (vouchers sheet, full specification, and so on) are their own sections. Adit chose: the skill proposes the section list from the page on the first platform it runs, QA confirms or edits it, and other platforms are matched by heading text with position as a fallback when the language differs. Proposed (not yet confirmed): file names `<step>-<section>-<platform>.png` in the run folder; infinite-scroll sections get one shot per loaded page up to the cap of 5.

- T-raffic and mocking (improvement 4), decided 2026-12-04: T-raffic is optional. The skill recommends it to QA (in the README and at the start of a run) but runs without it. Without it: scrolling and pagination are capped at 5, infinite-scroll sections are left out of the value comparison, and the report marks them as not value-compared.

- Passphrases, decided 2026-12-04: committed defaults file in the repo, `config.json` can override. Environment switch passphrases only; sign-in passwords stay with the QA.
- Recovery and results, my calls (not yet confirmed): after 10 failed logo taps the skill retries once, takes a screenshot, then stops and asks QA to switch by hand. `results.json` records environment, language, and build version and number per platform.

## What the repo does today (relevant facts)

- `config.example.json` has a single `environment` string that is only a report label, and one `web.url`.
- `scripts/adit_parity/config.py` rejects config keys containing password, token, secret and similar words, and credentials in URLs. The word "passphrase" is not in that list.
- `SKILL.md` has no rule for scrolling, full-page capture, or subpage screenshots. It only requires one screenshot per platform per step.
- `config.json` and `parity-runs/` are gitignored.

## Open questions

- Question 7 (answered 2026-12-04 by experiment): T-raffic works. One Map Local rule on `POST https://wwwpreprod.gdn-app.com/backend/brs-api/recommendations` served a fixed 10-item body (saved at `~/.t-raffic/mcp/map-local-bodies/parity-pdp-recs.json`) and the same items and prices rendered on iOS app, Android app and Mac Chrome (web, 390px, desktop UA). Setup each platform needs:
  - Mac: T-raffic system proxy on, its CA in the System keychain. Web in Mac Chrome needs nothing more.
  - iOS simulator: uses the Mac proxy. CA installed with `xcrun simctl keychain <udid> add-root-cert`.
  - Android emulator: boot with `-http-proxy http://127.0.0.1:8899`. Install the CA as a user cert through Settings (needs a screen lock). The Android app (non-debug, targetSdk 37) accepted it.
  - Hosts must be on T-raffic's SSL Proxying list: `wwwpreprod.gdn-app.com`, `bwa-preprod-gcp.gdn-app.com` (and `www.blibli.com` for production).
  - All three platforms must be on the same environment (Android started on production, iOS on preprod).
  - Placement matters: PDP uses `recs_product_page_campaign`; the rule matches every placement on that URL. Homepage infinite scroll is a different endpoint: `GET /backend/content-api/homepage-infinite-recommendations/TAB_1/v2/products?page=N&item_per_page=20` (the `page` param is where the cap of 5 applies).
  - Preprod returns an empty `content` list for recommendations. The populated shape came from an anonymous production call with a real production product.
  - Not working: emulator Chrome (mobile UA) stalled on the preprod PDP. Mobile-UA mweb is untested.
  - Language: iOS and Android apps were English, web Indonesian, so mocked section titles differ ("Frequently bought together" vs "Biasa dibeli bersamaan").
- Fallback if no mock is possible: cap at 5 and exclude infinite-scroll sections from value comparison.
- Still to ask: which sections count as infinite scroll and how to detect them; what a "page" and "subpage" are for screenshots (viewport shot, full page, or scroll segments), file naming and where they go in the run folder; whether to capture the environment, language and build/version in `results.json`; how the skill recovers if the logo-tap sequence fails after 10 taps; who owns the passphrases defaults file.
- Then: lay out approaches, size the work, write the design doc, get approval, then the plan.
