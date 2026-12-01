# UI and mapping parity: design

Status: draft for review. Date: 2026-12-01. Builds on `docs/superpowers/specs/2026-11-16-adit-qa-feature-parity-design.md` (Parity Pilot).

## Intent and why

Parity Pilot already runs the same steps on iOS, Android and mobile web. For each step it reports whether the platforms match on five aspects: reached, wording, elements, order and values. Claude judges these by looking at the screen, so two kinds of difference slip through:

- **Mapping differences.** The wrong value is shown in a UI slot. For example, a backend field is mapped to the wrong item, or a copy runner wording is put in the wrong place.
- **UI differences.** The content is the same, but padding, margin, size or colour differs.

Both kinds look like UI bugs to a user, but they have different causes and get fixed in different places.

This work adds **measured** comparison between Android, iOS and mobile web. Each difference is sorted into mapping or UI, and comes with enough evidence that a developer can triage it without going back to QA.

**Who uses the output.**
1. QA runs the tool and reports.
2. Dev decides whether the difference comes from the app, the backend, or new behaviour nobody disclosed, and then fixes it or escalates it.
3. The PM has the final say.

**The tool finds differences; it does not fix them.** It does not decide whether a difference is a bug, which platform is wrong, or why it happened.

## Goals

- Compare the same screen in the same state on Android, iOS and mobile web, element by element, in logical units (Android dp, iOS pt, CSS px), so that differences in screen density cancel out.
- Sort every difference into **mapping** or **UI**:
  - Mapping: a value appears in a different slot, is missing, or is formatted differently. This includes static wording.
  - UI: the content is the same, but size, position, spacing or colour differs. Correct text that wraps, truncates or overflows differently is also UI.
- Make the mapping class certain by controlling the input: mock responses whose values are unique markers.
- Give Dev the traffic evidence (requests and responses per platform) next to the screen evidence.
- When a reference exists and matches the build, say which platforms match it:
  - Figma for UI
  - the copy runner for wording
  - the API spec for fields
- When no reference exists, still report the difference, state which platforms agree, and mark it as needing a decision.
- Record PM decisions so the same difference is not raised again.
- Work on release builds.

## Non-goals

- Deciding whether a difference is a bug, which platform is wrong, or what caused it. This rules out root-cause features such as:
  - design-system lookups (for example the BLUE skills)
  - naming the component or variant behind a difference
  - translating app colours into token names
  - "likely source" labels
- Pixel-level image diffing. Screenshots are only sampled to find container edges and colours.
- In-app inspection: debug hooks, injected inspectors, Layout Inspector.
- Depending on one mocking tool. The repo must work with any mocker.
- Replacing per-platform screenshot or regression tests.

## Anti-goals (failure even if it technically works)

- **Knock-on noise.** One element moves and every element below it is flagged. Or a platform convention, or a font rendering difference, is reported as a difference.
- **Guessing.** A classification or element pairing presented as certain when it is a guess. Ambiguous cases must be labelled as such.
- **Missing evidence.** A difference without evidence: the screenshot crop, the measured numbers, and the marker trail or the traffic.
- **Asking twice.** Asking the PM to decide the same difference twice.
- **Hidden UI differences.** The current "spacing … with the same content" allowance in `defaults/allowed_differences.md` hides exactly the differences this work is meant to find.

## Constraints

- **Release builds.** There is no way to add code, hooks or instrumentation to the apps. The tool reads them from outside: the element tree plus a screenshot.
- **Python 3.9, standard library only** (README). The Android spike used Pillow and NumPy. The builder needs a standard-library PNG reader built on `zlib`; it can decode just the rows it needs. Spreadsheets (`.xlsx`) can be read with `zipfile` and `xml.etree`. YAML cannot be read without a dependency (see the research prompts).
- **Mocker agnostic.** The tool talks to mockers through files and through commands set in the config.
- **References.** Each reference covers something different, and any of them may be missing or out of date (old features, design drift):
  - Figma covers UI.
  - The API spec and the copy runner cover mapping. The copy runner is an Excel workbook opened in a browser.
- **Unstable backend data.** Some backend data changes between requests, some states only last a moment, and some data changes just by being looked at. So comparing live screens across platforms is not reliable.
- **Sign-in.** The QA signs in themselves. The tool never types, stores or reads passwords (unchanged).
- **Android limits** found in the spike:
  - Font scale must be pinned.
  - Animated screens never go idle, so `uiautomator dump` fails on them.
  - Compose screens expose only text and semantics nodes, with no ids or containers.
  - The same build can render the same screen in XML or in Compose depending on app state.

## Terms

- **Slot:** one place in the UI that shows one piece of content, for example "seller name in the chat header".
- **Marker value:** a mock value that is unique and easy to recognise, so whatever shows it on screen can be traced back to its field.
- **Reference:** a source of truth: Figma, the copy runner, the API spec, or a PM decision.
- **Logical unit:** Android dp, iOS pt or CSS px. On phones they are roughly the same size, so all three are compared directly.

## Approaches considered

**Reading the screen**
- **Naive image comparison.** Rejected. Screen densities, fonts and system UI differ, so everything differs.
- **In-app inspection** (debug hook, injected inspector, Layout Inspector). Gives exact values and component names. Rejected because:
  - it needs debug builds and code in each platform;
  - the compared apps are release builds;
  - it drifts into diagnosis.
- **Outside-in: element tree plus screenshot, converted to logical units.** Chosen by the user. The Android spike backs it (see Spike evidence). When checked against source code, its measurements were exact.

**Showing backend-side differences**
- **Run every platform against the live backend at the same moment and compare.** Rejected by the user: data that changes between requests, short-lived states, and data that changes when viewed make it unreliable.
- **Record once, replay to every platform.** One platform runs live through the mocker. The others are served those recorded responses, so all of them show identical data. Backend evidence then comes from comparing the traffic. (Designer's call.)

**Connecting a mocker**
- **(A) Commands in `config.json`.** Parity Pilot runs them at each step. (Designer's call.)
- **(B) Manual.** The QA runs the mocker and hands over the HAR files. This is the fallback when no commands are configured.

## Design

### Flow

This extends Parity Pilot's existing flow (intake, preflight, run, compare, render, publish).

1. **Intake (unchanged).** Steps come from the ticket. The QA also chooses which screens and states to compare.
2. **Scenarios.** Mock scenarios are generated from the API spec:
   - one scenario per state combination;
   - fields hold marker values.
3. **Mocker.** For each step:
   - the scenario is loaded through the mocker;
   - every platform's traffic goes through the mocker;
   - recording is on for the duration of the step.
4. **Capture**, per step and per platform:
   - the element tree
   - a screenshot
   - the scale information (density or scale factor, status bar and navigation bar sizes)
   - the HAR export
5. **Normalise** everything to logical units, relative to each element's parent.
6. **Pair** elements across platforms.
7. **Compare in layers** and classify each difference.
8. **Attach references** where they exist and match the build.
9. **Filter.** Allowed platform differences and past PM decisions are marked, not raised as new.
10. **Report.** The existing `results.json`, `report.md` and HTML report, extended.

### Capture and normalisation

**Android** (proven in the spike):
- **Capture:** `adb shell uiautomator dump` and `screencap`. Density comes from `wm density`: dp = px / (dpi / 160).
- **Setup:** pin font scale to 1.0 and lock rotation.
- **Status bar:** its height differs per device, so it is allowed for.
- **Footer elements:** anchored to the top of the navigation bar.

**iOS and mobile web** are not proven yet; see research prompts R1 and R2. Expected capture:
- iOS: an accessibility tree in points, plus a screenshot with a 2x or 3x scale factor.
- Mobile web: DOM rectangles and computed styles in CSS px.

Normalisation rules from the spike:

- **Horizontal position is compared relative to the parent,** under one of these anchors:
  - left, right, centre or stretch
  - proportional
  - column split: 1/2, 1/3, 1/4, 2/3 or 3/4

  This lets screens of different widths line up. The spike phones were 411 dp and 384 dp wide; the Figma frame is 360.
- **Vertical position is compared as the gap to the previous element,** not as an absolute y. A shift is then reported once, where it starts.
- **Tolerances.** These were tuned on the same data that produced them, so they need checking on new screens:

  | Check | Tolerance |
  |---|---|
  | Geometry | ±1.5 logical units |
  | Text width, phone vs phone | ±2.5 |
  | Text width vs Figma | 3 |
  | Background colour | CIE76 ΔE 5 |
  | Text colour, phone vs phone | ΔE 10 |
  | Text colour vs Figma | ΔE 12 |
  | Flat fills | ΔE < 1.5, since they are exact in a PNG |

  The expected text colour is the token colour, with its opacity, composited over the background.
- **Containers that the tree doesn't expose** (Compose) are inferred from the screenshot:
  - scan out from a text element for an exact flat fill, stepping over icons and text;
  - section dividers are found as bands of one colour.

  Dashed borders break this. When a container can't be measured, the report says "could not measure"; it never guesses.

### Pairing elements across platforms

Methods, in order of confidence:

1. **Marker value.** Exact. The same mock field is shown on each platform.
2. **Static text.** Exact match first, then a fuzzy match (similarity ≥ 0.75 after normalising quotes and line breaks). Short labels need an exact match: in the spike, "Report" fuzzily matched "Report seller".
3. **Position within the parent or section,** for elements without text such as icons and images. This is weaker, and the report labels it as such.

How unclear cases are handled:
- An element on one platform with no partner on the others is an `elements` difference (missing or extra).
- An element that could pair with more than one candidate is reported as **needs decision**, not guessed.

### Comparing in layers

Each pair is compared in this order. **Only the first layer that differs is reported:**

1. **Presence and order:** `elements`, `order`.
2. **Content:** `wording`, `values`. These are mapping differences.
3. **Geometry:** `layout` (new aspect). UI difference.
4. **Colour:** `colour` (new aspect). UI difference.

Knock-on effects are not reported separately:
- A row that is taller because its text is longer is reported once, under content.
- Elements that move only because an earlier element changed size are not flagged. Comparing vertical gaps handles most of this.

| What differs | Class | What makes it certain |
|---|---|---|
| A marker value shows in a different slot, or not at all | Mapping | The mock |
| Same value, different format (`Rp1.234.567` vs `1234567`, date formats) | Mapping (format) | The mock |
| Static wording differs | Mapping (copy) | Comparing platforms, plus the copy runner if available |
| Same content, different size, position or spacing | UI (`layout`) | Logical-unit measurement |
| Same content, different colour | UI (`colour`) | Screenshot sampling |
| Correct text that wraps, truncates or overflows differently | UI (`layout`) | Measurement |
| A platform convention | Allowed | `allowed_differences.md` or config |

### Mapping check

**Marker values** (designer's call on the details):
- **Strings:** short, unique, and still readable after truncation, for example `Toko A7`. Keep them close to realistic lengths, so they don't create layout differences of their own.
- **Numbers:** distinct, and still recognisable after formatting, for example 1234567 and 7654321.
- **Dates:** different for every field.
- **Images:** solid-colour PNGs, each in its own colour and served by the mocker. The image slot can then be identified from the screenshot.
- **Enums and booleans:** cannot be markers. They define the states, so they are covered by the scenario permutations.

**Locating a marker.** Search the element tree and the visible text for each marker, in every format it could appear in. A marker found in a different slot on one platform, or missing there, is a mapping difference.

**Settling an unclear case.** Change one field in the scenario and rerun that step. The slot that changes on each platform is the one fed by that field.

**Static wording.** Platforms are compared with each other. When the copy runner is available, its text is the expected value for the slot. How copy runner rows are linked to slots is still open (R3).
- **Proposal:** fuzzy-match each copy runner row to a Figma text layer, which tells us the slot. Figma's text only needs to be close to the copy, not correct.
- **Falls back to the QA:** rows that match nothing, or match more than one layer.

### Backend evidence: record once, replay

1. **Live run.** The first platform runs the step against the live backend through the mocker, with recording on.
2. **Replay.** The other platforms are served those recorded responses. Platforms mostly call the same endpoints but send different requests, so requests are matched on method, path and the parameters that select data. Headers and platform-specific parameters are ignored when matching. Their requests never reach the backend, so:
   - data that changes between requests is the same for everyone;
   - short-lived states are frozen;
   - data that changes when viewed only changes once.
3. **Compare the traffic and report it as facts:**
   - **Requests:** endpoint, API version, parameters and body fields. Ignored: fields that always change (timestamps, device ids, signatures). Marked but not raised: request differences the config lists as expected for each platform (user agent, platform or channel headers and parameters, app version).
   - **Responses:** their structure (which fields come back, their types, the API version), not their values.
   - **Read-only check:** for read-only requests only, resend the recorded request with another platform's identifying headers (user agent, platform, app version) and compare the response structure. Never do this for requests that change data (posting, adding to cart, claiming).

The report states traffic facts, for example "same responses on every platform, screens differ" or "iOS calls v2, Android calls v3". It does not label a likely cause.

The mapping check itself uses fully generated scenarios, so it does not depend on replay.

### Mocker interface

HAR is the file format exchanged in both directions. Parity Pilot runs the mocker commands defined in the config:

```json
"mocker": {
  "load":   "… {scenario_path}",
  "record": "… {platform} {run_dir}",
  "export": "… {platform} {har_path}",
  "replay": "… {har_path}",
  "reset":  "…"
}
```

- **Scenario files:** one per state combination. They use a neutral shape: a list of request matchers, each with its response (status, headers, body). The exact format is the builder's call. It can be HAR entries.
- **No commands configured:** the skill asks the QA to load the scenario by hand and give it one HAR per platform.
- **First adapter:** the existing mitmproxy setup, written as the example config.

### References

| Reference | Covers | Used for |
|---|---|---|
| Figma | Geometry, colour, the text layer's position | UI. Its text is used only to find elements and to link copy runner rows to slots, never as the expected wording. |
| Copy runner | Wording, per language | Expected static text |
| API spec | Fields, types, states | Scenario generation and expected values |
| PM decisions | Accepted differences and values | Not raising the same difference twice |

**Every reference must be confirmed to match the build under test.** The Account Page Revamp Figma, for example, designs a feature that hasn't shipped, so comparing 15.1.0 against it is meaningless.

**When a reference exists,** the report says which platforms match it.

**When none exists,** the report gives only the agreement facts, for example "iOS and web agree, Android differs", and marks the difference **needs decision**.

### PM decisions file

The location is set in the config, so the team can share it. Each entry has:
- screen
- slot
- aspect
- the platforms and the values that were accepted
- the decision: bug, accepted, or design out of date
- the Jira ticket where the PM decided
- the date

On later runs:
- A matching difference shows as "decided (SEA-xxxx)" and is not raised as new.
- An entry stops matching when the values change, so a regression shows up again.

### Report and `results.json`

- **Verdicts are unchanged:** MATCH, DIFF, MISSING, BLOCKED, N/A.
- **New aspects:** `layout` and `colour`.
- **Each entry in `diffs` gains:**
  - `class`: mapping or UI
  - the elements involved, per platform, with their logical-unit measurements and screenshot crops
  - marker evidence (field to slot), for mapping differences
  - a reference block: the source, whether it is confirmed for this build, and which platforms match it
  - a status: new, decided (with ticket), or needs decision
- **The traffic comparison** is attached to each step.
- Field names are the builder's call.

### Allowed differences change

`defaults/allowed_differences.md` currently allows "different system fonts, spacing and safe-area insets with the same content". Narrow it to:
- safe-area insets
- system font rendering, within the text tolerances above

Spacing differences between app elements must be reported.

## Spike evidence (Android, 2026-11-30 to 2026-12-01)

Setup:
- Phones: Samsung A52 (420 dpi) and Samsung S731B (450 dpi).
- Build: the same 15.1.0 build on both phones.
- Environment: QA (= QA2 = UATB), with a test account.
- Capture method: from outside the app (`uiautomator dump` plus `screencap`).

**Phone vs phone**
- Every element matched once converted to dp: 73 of 73 on the Account page (XML views) and 13 of 13 on Settings (Compose).
- 7 of 7 planted differences were caught.
- This only held after adding parent-relative anchors, the column-split rule, the status-bar allowance and the tolerances.

**Figma vs app: Report seller** (Seller Chat; Figma file `mccKTPSMCZqunDR6lxRCz2`, node `32:23602`). Both phones found the same five differences:

1. Radio rows 6 dp taller, labels 4 dp further right.
2. A larger info banner: inner height 38 dp vs 32, text further in.
3. Buttons 48 dp tall vs 36.
4. Uploader fill `#F1F2F2` vs `#F9F9FA`, and a dashed border vs a solid one.
5. "phishing" in the app vs "phising" in Figma.

Planted differences: 3 of 3 caught.

To validate accuracy, the measurements were checked by hand against the app and design-system source. They were exact: label offset 26 vs 22 dp, banner text inset 43 dp, button 48 dp. This check was only done to validate the spike and is not a tool feature.

**Limits found**
- Font scale must be pinned. The A52 defaulted to 0.9.
- Animated screens (Home) can't be dumped.
- Compose exposes text only.
- Coachmarks get in the way.
- Dashed borders break container detection.
- The uploader tile size is computed from the screen width, so it legitimately differs between phones.

The spike scripts are in a session scratchpad and may be gone. The rules above are the part worth keeping.

## What is decided and what is a call

**Decided with the user**
- Purpose: cross-platform parity. Report differences with evidence; don't rule on them.
- QA reports, Dev triages, PM decides.
- The mapping and UI classes as defined above. Wording is mapping. Correct text that breaks the layout is UI.
- Outside-in reading, because the apps are release builds.
- Mocks are permutations of states from the API spec, served by a mocker. The repo stays mocker agnostic.
- The copy runner is the reference for wording. Figma ideally holds the copy, but often doesn't.
- The tool finds differences; it doesn't fix them. No design-system plug-in, no root-cause labels.

**Designer's calls (please check)**
- Comparing in layers and reporting only the first layer that differs.
- Marker values, and changing one field to settle unclear cases.
- Record once, replay to every platform; traffic comparison as facts; the read-only check.
- HAR plus config commands, with manual mode as the fallback.
- Linking copy runner rows to slots through Figma text layers.
- The PM decisions file, with Jira links.
- New aspects `layout` and `colour`, and a `class` field on every difference.
- Narrowing the spacing allowance.
- A standard-library PNG reader instead of Pillow and NumPy.
- **Build order:**
  1. Android end to end: the scenario pass, the layered comparison phone vs phone, and the comparison against Figma
  2. iOS and web capture, once R1 and R2 report
  3. mapping with markers
  4. the traffic pass, once R4 reports
  5. copy runner
  6. decisions file

## Open questions and risks

1. **iOS release builds.** A release `.ipa` only runs on a real device, while the existing design limits Parity Pilot to the simulator and emulator. Depending on R1, physical devices may be needed. That decision belongs to the owner.
2. **Mocker certificates.** Release builds may not trust the mocker's HTTPS certificate:
   - Android 7+ ignores user-installed CAs unless the app opts in.
   - Certificate pinning blocks interception.

   Confirm which builds the existing mitmproxy setup can intercept (R4). If release builds can't be intercepted, the mapping check needs a build that trusts the proxy.
3. **The copy runner.** How rows identify slots, how to read the workbook, and whether it is current (R3).
4. **The API spec.** Its format and location, and how to keep the number of permutations manageable (R5).
5. **Cross-platform tolerances.** Android vs iOS text shaping differs more than phone vs phone does. The tolerances need checking in R1 and R2.
6. **The same API on every platform? Mostly yes (owner, 2026-12-01).** All three platforms usually call the same endpoints, so one spec generates scenarios for every platform, and one marker can be traced on all of them. Their requests do differ, including headers. Consequences:
   - **Replay matching:** a request matches on method, path and the parameters that select data. Headers and platform-specific parameters are ignored, so a recording from one platform can serve the others.
   - **Traffic comparison:** request differences that are expected per platform (user agent, platform or channel headers and parameters, device ids, app version) are listed in the config, the same way allowed UI differences are. They are marked, not raised.
   - **The exceptions:** where a platform calls a different endpoint, the report states that as a traffic fact. The scenario then carries a response for each endpoint, and the markers need a field map for that platform. R4 and R5 check how common this is.

## Left to the builder

- `results.json` field names and the HTML layout.
- The scenario file format, and how matching rules ignore parameters that always change.
- Tuning tolerances and fuzzy-match thresholds from R1 and R2 data.
- How differences that need a decision are presented.
- Module layout under `scripts/adit_parity/`.

## Calls added after the builder check (designer's calls, please check)

- **Two kinds of pass.**
  - **Scenario pass (always).** The mocker serves the generated scenarios. This pass feeds every comparison layer: mapping, layout and colour.
  - **Traffic pass (optional, on screens the QA picks).** The first platform runs live with recording on, and the others are served the replay. This pass adds only traffic evidence and a view with real data; no mapping differences come from it. It needs R4.

  The scenario pass is built first.
- **Who writes the differences.** On screens the QA picks for measurement, the scripts write the differences for every aspect they can measure. Claude's observations by eye are kept only for what the scripts couldn't measure, and are marked "by eye". All other steps keep today's comparison by eye, unchanged.
- **Visible part of the screen first.** Version 1 compares what is visible at each step. The Figma frame is cropped to the same region, lined up on a shared top element. Full-length screens are a later stage, because they need scrolling, stitching captures together and removing duplicates on all three platforms.
- **Getting back to the screen.**
  - Claude re-drives the steps for each scenario, using deep links where the app supports them. Replayable scripts stay a non-goal.
  - The QA picks the scenarios. The default is that every state value appears at least once, not every combination.
  - The report lists the combinations that weren't run.
- **Sensitive traffic.**
  - HAR files are redacted before they go into the report, the zip or Jira. That covers `Authorization`, `Cookie`, `Set-Cookie`, token-like headers and query parameters, and personal fields listed in the config.
  - The read-only check is off by default. When it's on, it runs through the mocker, so Parity Pilot never holds session tokens.
- **Order against the research.** Android is built end to end first, since it's proven. iOS and web join once R1 and R2 report.

## Research prompts

Each prompt below is self-contained. Paste one into a new Claude Code session opened in this repo. All of them are throwaway spikes:
- scripts go in the session scratchpad;
- nothing is committed;
- findings go to `docs/research/<date>-<topic>.md`, at most two pages.

### R1. iOS capture spike

```
You're in the Parity Pilot repo. First read
docs/superpowers/specs/2026-12-01-ui-and-mapping-parity-design.md, especially
"Capture and normalisation", "Pairing elements" and "Spike evidence".

Goal: find out whether we can read an iOS screen from outside the app, on the
kind of build QA tests, well enough to compare it element by element with
Android in logical units. This is a throwaway spike: scripts in the session
scratchpad, no tests, nothing committed.

Answer these, with evidence (commands, output, screenshots):

1. Builds. Which iOS artifacts does the team produce for QA (check
   config.json, the iOS project, or ask the QA)? A release .ipa runs only on
   a real device; the simulator needs a simulator build. Which of these works:
   (a) simulator with a Release-configuration simulator build,
   (b) real device with a release/TestFlight/ad hoc build?
2. Element tree. Find a tool that returns the accessibility tree with frames
   for an app we can't add code to. Try in this order and stop at the first
   that works well: (a) the iOS simulator MCP tool Parity Pilot already uses
   (its UI describe call), (b) idb `ui describe-all`, (c) WebDriverAgent /
   XCUITest snapshot of XCUIApplication(bundleIdentifier:) (a real device
   needs WDA signed with a developer team). For each, record: the fields
   (label, value, identifier, type, frame), the units (points?), whether
   SwiftUI and UIKit containers show up or only accessibility elements, and
   whether it works while the screen animates.
3. Scale. Get the screenshot size in pixels and the scale factor (2x/3x) so
   frames in points map onto screenshot pixels. Measure the status bar, nav
   bar and home-indicator safe area in points.
4. Text size. How to pin Dynamic Type to the default size on the simulator
   (`xcrun simctl ui <udid> content_size`) and on a device.
5. Side-by-side. Capture one shipped screen that exists on both platforms.
   Report seller in Seller Chat is the Android reference (Figma file
   mccKTPSMCZqunDR6lxRCz2, node 32:23602). Capture the same screen on Android
   with adb only (`uiautomator dump` + `screencap`, density from
   `wm density`; do not use ARTEMIS), convert both to logical units, and pair
   the elements with the rules in the design doc. Give a table: element, iOS
   pt, Android dp, difference. Mark which differences look like platform
   conventions and which don't.
6. Limits. List anything like Android's "animated screens can't be dumped"
   or "Compose exposes text only".

Rules: the QA signs in themselves; never type, store or read passwords.
Ask before installing tools (brew, pip) or installing apps on a device.
If a path needs signing or an account you don't have, stop and say exactly
what's needed. Don't commit.

Deliver docs/research/<date>-ios-capture.md (at most two pages): the
recommended capture path, what failed (exact errors), fields and units, the
side-by-side table, the limits, and open questions for the owner, including
whether physical devices are needed.
```

### R2. Mobile web capture spike

```
You're in the Parity Pilot repo. First read
docs/superpowers/specs/2026-12-01-ui-and-mapping-parity-design.md, especially
"Capture and normalisation", "Pairing elements" and "Spike evidence".

Goal: find out how to read a mobile web page element by element in CSS px so
it compares with Android dp and iOS pt. This is a throwaway spike: scripts in
the session scratchpad, nothing committed.

Answer these, with evidence:

1. Which browser counts as "mobile web" for QA? Compare (a) desktop Chrome
   with device emulation via the chrome-devtools tools (Parity Pilot today
   uses a 375x812 viewport) and (b) real Chrome on an Android phone through
   remote debugging (adb forward + DevTools protocol). Note differences in
   fonts, device pixel ratio, browser UI and viewport height, and safe areas.
   Recommend one.
2. Element data. With a script run in the page, collect for each visible
   element: tag, role, text, getBoundingClientRect (CSS px), computed color,
   background-color, border, font-size, line-height, font-family, and its
   ancestor chain. Propose a rule for which elements count (leaf text, images,
   buttons, containers with a background or border) and which wrappers to
   skip. Check whether pseudo-elements and background images need handling.
3. Settling the page. Lazy loading, sticky headers, carousels and animations:
   how to get a stable capture (reduced-motion emulation, injected CSS that
   disables animations, waiting for the network to go idle).
4. Width. The Android spike phones were 411 dp and 384 dp wide; Figma frames
   are 360. Recommend the viewport width(s) to use, and check that the
   parent-relative anchor rules in the design doc handle the differences.
5. Traffic. Can the browser's traffic go through a proxy/mocker (Chrome proxy
   flag, or the phone's proxy for real Chrome)? Can we export a HAR per run
   (DevTools network export or the protocol)?
6. Side-by-side. Ask the QA for one shipped page that exists on mobile web
   and in the app. Capture both (Android with adb only, `uiautomator dump` +
   `screencap`; no ARTEMIS), pair the elements with the design doc's rules,
   and give a table: element, web px, Android dp, difference.

Rules: the QA signs in themselves; never type, store or read passwords.
Don't commit.

Deliver docs/research/<date>-web-capture.md (at most two pages): the
recommended browser setup, the capture script outline, the element rule,
how to settle the page, the side-by-side table, the limits, and open
questions.
```

### R3. Copy runner research

```
You're in the Parity Pilot repo. First read
docs/superpowers/specs/2026-12-01-ui-and-mapping-parity-design.md, especially
"Mapping check" and "References".

Goal: understand the copy runner, the Excel workbook that holds UI wording,
well enough to use it as the expected text for each UI slot. Ask the QA for
the link to one copy runner (ideally the Seller Chat / Report seller one).

1. Access. Open it in Chrome through the browser tools. Don't edit anything.
   Find a way to get the data without scraping the grid (Excel Online draws
   the grid as an image): download as .xlsx, or another export. Note whether
   it needs SSO and how long access lasts.
2. Reading. Confirm the .xlsx can be read with the Python standard library
   (zipfile + xml.etree); shared strings and merged cells are the usual traps.
3. Structure. Sheets and columns (key, English, Indonesian, screen, element,
   notes, status, version or date), and how a row says where its text goes:
   a string key (like report_seller_reason_scam_subtitle in the Android
   strings.xml), a screen and element description, a Figma link, or nothing.
4. Placeholders. How dynamic parts are written (%s, {name}, [amount]).
5. Currency. How to tell which row is current when wording changed; whether
   one workbook covers a feature or many.
6. Linking. Try the design doc's proposal on Report seller: fuzzy-match each
   row to a Figma text layer (similarity >= 0.75) and to the app's
   strings.xml. Report how many rows link cleanly, how many are ambiguous,
   and how many link to nothing.

Rules: copy only a small sample of the workbook into the findings file. Don't
commit.

Deliver docs/research/<date>-copy-runner.md (at most two pages): the access
method, the structure, the linking results, and a recommendation for how
rows map to slots.
```

### R4. Mocker and HAR research

```
You're in the Parity Pilot repo. First read
docs/superpowers/specs/2026-12-01-ui-and-mapping-parity-design.md, especially
"Backend evidence: record once, replay" and "Mocker interface".

Goal: confirm that the mocker interface (HAR files plus config commands)
works with the team's existing mitmproxy setup, and would work with another
mocker. Ask the QA where the mitmproxy setup lives and how it's started.

1. Interception. Which builds can it intercept: Android release, Android
   debug, iOS release, iOS simulator builds, and mobile web? Check for
   Android's user-CA rule (network_security_config) and certificate pinning.
   This decides whether the mapping check can run on release builds.
   For one screen, compare the endpoints each platform calls: same API, or a
   different one (for example a web backend-for-frontend)? If they differ,
   a recording from one platform can't be replayed to another.
2. Serving scenarios. Can it serve a scenario file (request matchers plus
   responses)? What's the smallest way to load one through a command?
3. Recording. Can it record per platform (separate ports, client IP or user
   agent) and export HAR?
4. Replay. Can it replay a HAR per endpoint, with matching that ignores
   parameters that always change (timestamps, nonces, signatures)? What
   happens with requests that aren't in the recording?
5. Commands. Write the five config commands from the design doc (load,
   record, export, replay, reset) for mitmproxy and run them end to end on
   one screen: Android live and recorded, then iOS or web served the replay.
   Check that the screens show identical data.
6. Portability. Briefly check that a second tool (for example WireMock or
   Proxyman) could fill the same five commands.

Rules: don't change shared proxy settings or certificates without asking.
Don't commit.

Deliver docs/research/<date>-mocker-har.md (at most two pages): what can be
intercepted, the working command set, the replay matching rules, the gaps.
```

### R5. Scenario generation from the API spec

```
You're in the Parity Pilot repo. First read
docs/superpowers/specs/2026-12-01-ui-and-mapping-parity-design.md, especially
"Mapping check" and "Mocker interface".

Goal: design how mock scenarios with marker values are generated from the
API spec for one screen. Ask the QA where the API specs live; use the
Report seller or another Seller Chat endpoint as the example.

1. Spec. Which format (OpenAPI 3 JSON or YAML, Postman, something else),
   where it lives, and whether it matches what the backend really returns
   (compare with a recorded live response). Parity Pilot is standard-library
   only, so YAML needs a decision: convert once to JSON, or allow one
   dependency. Check whether Android, iOS and web use the same endpoint for
   the example screen; if not, propose a field map so one marker can be
   traced on every platform.
2. States. Which fields define states (enums, booleans, nullable or optional
   fields, empty vs non-empty lists, long vs short text)? How many
   combinations does a full permutation give, and how far does each-choice or
   pairwise coverage cut that? Recommend a default.
3. Markers. Propose marker values per type that survive UI formatting and
   truncation and stay realistic in length: strings, numbers, prices, dates,
   image URLs (solid-colour images served by the mocker). Check against the
   app how prices and dates are formatted.
4. Output. Generate the scenarios for the example endpoint in the neutral
   scenario format from the design doc, and list each marker with the field
   it stands for.

Rules: don't commit.

Deliver docs/research/<date>-scenario-generation.md (at most two pages): the
spec format and gaps, the state-selection rule, the marker rules, and one
generated example.
```
