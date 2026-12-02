# Parity Pilot improvement plan

Repo: `gdncomm-aditya-h/blibli-platforms-checker` (skill `adit-qa-feature-parity`)
Date: 2026-12-02 (revised: `index.html` is now the mandatory primary output)
Status: draft for review. Built from the repo, the 2026-12-01 repo spec, and the 2026-12-01 brainstorm session. The outcome of the 2026-12-01 meeting is not known to this plan, so those items are marked **[confirm]**.

---

## 1. Helicopter view

### Today

Parity Pilot is one Claude Code skill. One ticket goes in. It drives the same steps on iOS, Android and mobile web, and Claude records what it saw per step in `results.json`. `run.py report` computes a verdict per step (`MATCH`, `DIFF`, `MISSING`, `BLOCKED`, `N/A`) and renders `report.md`, `report/index.html`, a zip, an optional Jira comment and an optional PPTX.

Four weaknesses:

1. **Noise.** Platforms are compared blindly. Different data (prices, A/B flags, stock) shows up as a difference.
2. **Judgement by eye.** Claude judges wording, elements, order and values from screenshots. Mapping bugs (wrong value in a slot) and UI bugs (padding, size, colour) both look like "DIFF" and are not separated.
3. **No memory.** Every run re-drives and re-observes everything. A ticket that touches one part of checkout pays for the whole checkout.
4. **Text-first output.** `report.md` is the main artifact and `index.html` is a side product. QA cannot easily see platforms side by side, read notes next to evidence, or see the structure of a screen. Nothing lists several runs.

### Target

Four tracks, one pipeline:

```
Ticket
  -> Platform picker (which platforms does this ticket touch?)
  -> Controlled data (dimock: same input on every platform)
  -> Skill 1: Platform correctness (each platform vs sources of truth)
        sources: Figma, API spec, important URLs and tickets
        uses: region cache, traffic capture, UI structure
  -> Skill 2: Platform compare (reads Skill 1 results)
  -> Report page (index.html, mandatory): verdicts, side-by-side comparison,
       region diagram, evidence, sources used, notes, "cached / fresh" per region
  -> Runs home page (runs/index.html): every run in one list
  -> Derived text: report.md (for Jira and pasting), zip bundle
```

| Track | Owner | What it gives the whole tool |
|---|---|---|
| Traffic and dimock | Yusuf | Same data on every platform. Without it, every diff is noise. |
| NetworkInterceptor | Jalu | Per-platform request and response capture. Separates mapping bugs from UI bugs. |
| UI deconstruction | Jalu | Screens reduced to comparable structure in logical units (dp, pt, px). |
| Caching | Adit | Re-observe only the region a ticket touches. |

**Dependency rule.** Caching depends on the other three. A cache entry is only valid if the data is deterministic (dimock) and the screen can be reduced to stable structure (UI deconstruction). So Phase 0 (shared schema) comes before everything else.

---

## 2. Open decision that blocks the design

**The two documents disagree.**

- Repo spec (2026-12-01): the tool finds differences. It does **not** decide which platform is wrong or whether a difference is a bug.
- Confluence "QA caching mechanism" v3: Skill 1 **does** decide, per platform, using Figma, API spec and URLs as sources of truth.

**Proposed resolution (my call, please confirm):** both hold at different layers.

- Skill 1 reports "platform X matches / does not match source Y". It does not say why or whether to fix it.
- Skill 2 reports "platforms agree / disagree" and, when sources exist, which side the source supports.
- Neither skill names root cause, component, or design token. That stays out of scope, as the repo spec says.
- With no source of truth, the result is a plain diff marked "needs PM decision", low confidence.

**[confirm]** whether the 2026-12-01 meeting settled this.

---

## 3. Goals, non-goals, anti-goals

### Goals

- Compare the same screen in the same state, element by element, in logical units.
- Sort every difference into **mapping** or **UI**.
- Make the mapping class certain by using mock responses with unique marker values.
- Give Dev the traffic next to the screenshots.
- Use sources of truth (Figma for UI, API spec for fields, linked tickets) when they exist and match the build.
- Re-observe only the region a ticket touches.
- Record PM decisions so the same difference is not raised twice.
- Work on release builds.
- Make `index.html` the mandatory primary output. QA reads the comparison, diagrams, data and notes in one local page. `report.md` is derived from the same data.

### Non-goals

- Root cause, "likely source", design-system lookup, token naming.
- Pixel-level image diffing (screenshots are sampled only to find edges and colours).
- In-app inspection (debug hooks, injected inspectors, Layout Inspector).
- Depending on one mocking tool. The repo must work with any mocker.
- Copy-runner (Excel wording) checks. Removed from scope on 2026-12-01.
- Replacing per-platform screenshot or regression tests.
- Font, padding and zoom inside the cache schema (kept out on purpose).

### Anti-goals (failure even if it technically works)

- **False MATCH from a stale cache.**
- **Knock-on noise.** One element moves and everything below it is flagged.
- **Guessing shown as fact.** Ambiguous pairing or classification must be labelled.
- **Diff without evidence.**
- **Asking the PM the same question twice.**
- **Hidden UI differences.** The "spacing with the same content" allowance in `defaults/allowed_differences.md` hides what this work should find.

---

## 3A. Output: `index.html` is the report

### Rule

Every run **must** produce `report/index.html`. If the page cannot be built, the run fails with an error. It does not fall back to `report.md` alone. `report.md` and the Jira comment are generated from the same `report-data.json` that feeds the page, so the three never disagree.

### Two pages

| Page | Scope | Purpose |
|---|---|---|
| `runs/index.html` (home) | all runs | One row per run: ticket, date, build, platforms, verdict counts. Filter by verdict or platform. Links into each run. Also shows the PM decision log and which regions are cached. Rebuilt after every run from each run's `report-data.json`. |
| `<run>/report/index.html` | one run | Everything QA needs for that ticket, in the panels below. |

### Panels on the run page

| Panel | What QA sees | Fed by |
|---|---|---|
| Summary | Ticket, build, env, platforms picked and why, mock status per platform, verdict counts | Intake, preflight |
| Compare | Per step, iOS, Android and web side by side: screenshot crop, texts, elements, values, measured sizes in dp/pt/px. Differences highlighted and labelled `MAPPING` or `UI`. | Phase 2, 4 |
| Region diagram | The screen as a tree of regions, coloured by verdict. Click a region to jump to its evidence. Regions served from cache are marked. | Phase 0, 5 |
| Data | Request and response per platform next to the screen, with marker values highlighted in the UI structure | Phase 1, 2 |
| Sources | Figma node, API spec field and ticket used for each verdict, with version and date. Missing sources listed as `UNVERIFIABLE`. | Phase 3 |
| Notes and decisions | QA note per difference, and a PM decision (accepted, bug, needs decision). A decided difference shows as already decided on later runs. | Phase 4 |
| Evidence | Full screenshots, videos, raw traffic, raw structure | Existing capture |

### Mechanics (my calls)

- **Self-contained and offline.** One HTML file with inline CSS and JS. The run data is embedded in the page as JSON, so it opens from disk (`file://`) with no server. Screenshots and videos sit next to it in `report/shots/` and `report/video/`. No CDN, so it works on the office network and can be zipped and sent.
- **Diagrams are generated, not drawn by hand.** The region tree and verdict colours are rendered from `report-data.json` by the page's own JS (inline SVG). There is no external diagram dependency.
- **Notes persistence.** A static page cannot write to disk. Proposed: notes and decisions are kept in the browser (`localStorage`), with an **Export decisions** button that downloads `decisions.json`. The next run reads `decisions.json` from the runs folder. This keeps the page a plain file. The alternative is a tiny local server that writes notes directly; it is simpler for QA but adds something to start and keep running. See decision 8.
- **Page size.** Large screenshots stay as files. The data JSON stays small because traffic and raw structure are linked, not inlined.
- **Light and dark mode.** A toggle in the page header. First visit follows the OS setting. A click overrides it and is remembered in the browser. All colours, including the region diagram, come from CSS variables, so both themes cover every panel.
- **Layout reference.** The approved mockup is `docs/mockups/report-page-mockup.html` (synthetic data). The real page follows its panel order and behaviour.
- **Accessibility and print.** Plain HTML, keyboard reachable, a print stylesheet so QA can save a PDF.

### What this changes about the report text

`report.md` shrinks to a short summary and a link list. It exists for the Jira comment and for pasting into chat, not for reading the comparison.

---

## 4. Phases

Each phase lists what changes, the output, and how we know it is done.

### Phase 0: Contract (shared schema)

**Why first.** Caching, UI deconstruction and the comparators all need the same definition of "a part of a screen". Without it, three tracks build three schemas.

**What changes**
- New `docs/schema/region.md` plus a JSON schema file. No runtime code yet.
- Defines a **region**: stable key (`accessibilityIdentifier` on iOS, resource id on Android, `data-testid` or selector on web), a cross-platform logical name, bounds in dp/pt/px, observed texts, element list, values, and a fingerprint.
- Defines a **source-of-truth reference** (Figma node, API field path, URL, ticket id) and how a verdict points at it.
- Defines the verdict set for Skill 1 and Skill 2 (see section 5).
- Extends `results.json` with a version field so the old format still reads.

**Output**
- Schema doc and JSON schema.
- Two real examples (one checkout region, one product-detail region) filled in by hand.
- Written sign-off from Jalu (UI deconstruction) and Yusuf (dimock) that the schema fits them.
- `report-data.json` contract: the one file the page, `report.md` and Jira comment are all built from.
- Page skeleton: `index.html` is built from `report-data.json` with the Summary and Evidence panels. The run fails if the page is not produced. Later phases add one panel each.
- Runs home page: lists runs from their `report-data.json`.

**Done when:** Jalu and Yusuf can each write their output against the schema without asking a question.

### Phase 1: Controlled input (dimock and traffic)

**What changes**
- `scripts/adit_parity/` gets a small mock-adapter boundary: the repo says "use a mock with these unique-marker responses" and does not care which mocker runs. Marker values are unique per field, for example `MK-price-001`, so a value in the wrong slot is provable.
- Preflight checks that the mock is active on all three platforms before a run starts. If not, the run is `BLOCKED`, not "DIFF".
- Interim fallback while dimock is not ready: record the real API response per platform and compare responses first. A difference in data is reported as **data difference, not a UI diff**.

**Output**
- Mock-adapter doc and one reference adapter (whatever Yusuf's tool is).
- Preflight result in `report.md`: "mock active: iOS yes, Android yes, web yes".

**Done when:** the same ticket, run twice, shows the same values on all three platforms.

### Phase 2: Evidence capture (NetworkInterceptor and UI structure)

**What changes**
- Per platform, capture request and response per step, next to the screenshot. Android via `adb` plus proxy, iOS via simulator proxy, web via chrome-devtools network log. Final mechanism is Jalu's call **[confirm]**.
- UI structure capture per region in logical units (accessibility tree, view hierarchy, DOM). No in-app hooks.
- Mapping check: marker values from the mock are searched in the UI structure. Marker in a different slot than the API field says = mapping bug. Marker missing = mapping bug. Same marker, same slot, different size or colour = UI bug.

**Output**
- Per step: `traffic/<platform>-<step>.json`, `structure/<platform>-<step>.json`.
- Page: the **Data** panel (traffic next to the screen, marker values highlighted) and the **Compare** panel with measured sizes and `MAPPING` / `UI` labels.
- Each difference carries: class (`MAPPING` or `UI`), screenshot crop, measured numbers, marker trail or traffic.

**Done when:** on a synthetic example with one planted mapping bug and one planted padding bug, the tool reports exactly those two and nothing else.

### Phase 3: Skill 1, platform correctness

**What changes**
- New skill file for per-platform correctness.
- **Platform picker:** the ticket decides which platforms run. Signals: ticket labels, components, text such as "Android only", linked PRs by repo. If unsure, ask QA once. A wrong pick is a known risk (R6).
- **Source collection:** Figma node (UI), API spec (fields), important URLs and linked tickets. Missing sources are listed, not guessed.
- Runs one platform at a time against the sources and the Phase 2 evidence.
- Conflicting sources (Figma says one thing, API spec another) go to QA and are never resolved silently.

**Output** per platform and region: `CORRECT`, `INCORRECT` (typed `UI` or `MAPPING`), `UNVERIFIABLE` (no source), `BLOCKED`, `N/A`. Each with evidence and the source it was judged against. On the page: the **Sources** panel and the first version of the **Region diagram** (regions coloured by verdict).

**Done when:** one real ticket (a tiny checkout change) gives a per-platform verdict list with evidence for every `INCORRECT`.

### Phase 4: Skill 2, platform compare

**What changes**
- New skill file that reads Skill 1 results. It does not re-drive the apps.
- Outcome table:

| Skill 1 result | Skill 2 outcome |
|---|---|
| Both correct, same | `MATCH` |
| One platform incorrect | `PLATFORM DIFF` on that platform |
| Both incorrect, same way | `SHARED DEFECT` (not a MATCH) |
| No source available | blind compare, low confidence, "needs PM decision" |

- Stores PM decisions (platform, region, difference signature, decision). A matching signature is not raised again.
- Replaces the current blanket spacing allowance in `defaults/allowed_differences.md` with measured tolerances (for example a platform-convention list). Tolerances are explicit and listed in the report.

**Output:** the run page's **Compare** panel with the outcome table and evidence per row, the **Notes and decisions** panel with Export decisions, and the runs home page showing the decision log. `report.md` is regenerated as the short summary.

**Done when:** a repeat run of the same ticket does not re-raise a decided difference.

### Phase 5: Region cache (store and write-back)

**What changes**
- Local region store, keyed by platform + app build + environment + region key. Format stays JSON-compatible with `results.json`.
- Intake: QA names the scope (which region the ticket touches). Simple and reliable first.
- Lookup: cache hit reuses the stored observation and verdict. Miss or stale re-observes only that region and writes it back.
- Navigation still runs: the tool must still reach the screen (cart, signed-in account). Cache saves observing and comparing, not walking.
- Report marks each region `cached` or `fresh`, with the date and build. On the page, cached regions are marked in the Region diagram and the Summary shows how many regions were reused.

**Output:** a re-run of a known flow with one changed region observes only that region.

**Done when:** token use for the tiny-checkout-change case drops measurably against a full run. Target number is a **[confirm]** decision. Record the baseline first.

### Phase 6: Invalidation, auto-probe, screen graph (roadmap, not Hackweek)

- **Invalidation:** expire a region on new build, environment change, changed Figma node, changed API spec, or changed ticket.
- **Cheap probe:** compare a small fingerprint of the whole screen, re-observe only the regions that changed. Needs dimock first, otherwise it flaps.
- **Screen graph:** nodes are screens per platform, edges are actions. A ticket that is a subset of a known flow walks the cached path and drives only new nodes. Graphify-style navigation.
- **Scope from code diff:** derive the touched region from the PR. Precise but needs repo access and a code-to-UI mapping.

---

## 5. Verdict sets

| Skill | Values |
|---|---|
| Skill 1 (per platform, per region) | `CORRECT`, `INCORRECT-UI`, `INCORRECT-MAPPING`, `UNVERIFIABLE`, `BLOCKED`, `N/A` |
| Skill 2 (across platforms) | `MATCH`, `PLATFORM DIFF`, `SHARED DEFECT`, `BLIND DIFF (low confidence)`, `BLOCKED`, `N/A` |

Existing values `MATCH`, `DIFF`, `MISSING`, `BLOCKED`, `N/A` map onto these. `MISSING` becomes "Skill 1 `BLOCKED` with reason: step not reachable". Old `results.json` files keep reading through the version field.

---

## 6. Risks and solutions

| # | Risk | Effect | Solution |
|---|---|---|---|
| R1 | Stale or wrong cache entry | False MATCH, the worst failure | Key by platform + build + env. Never serve across them. Show `cached` and its date per region. Add a "force fresh" flag. |
| R2 | Dynamic data (price, stock, A/B flags) | Fingerprint flaps, constant noise | Dimock before auto-probe. Until then, scope by QA name and compare traffic first. |
| R3 | Missing stable IDs on some platform | Cross-platform region mapping is unreliable | Audit ids on the target screens in Phase 0. Untagged regions are not cached. File tickets to add ids. |
| R4 | Cache depends on three other tracks | Slips if any track slips | Phase 0 schema first. Phases 5 and 6 are last. Phases 1–4 are useful without the cache. |
| R5 | Navigation cost stays | Cache saves less than expected for deep screens | Deep links and seeded carts through dimock. Measure walk cost separately from observe cost. |
| R6 | Wrong platform picked from the ticket | Ticket checked on the wrong platforms | Show the pick and its reason. QA confirms before the run. Ask once if signals conflict. |
| R7 | Conflicting or wrong sources (Figma vs API spec, outdated Figma) | Wrong verdict with high confidence | Conflicts go to QA. Record the source version and date. Over-trusting Figma is shown as a warning in the report. |
| R8 | Knock-on noise from one moved element | Report floods with false diffs | Compare by region and relative position, not absolute. Flag the root move once and group the rest under it. |
| R9 | Android helpers and the 3-platform run are not yet checked live | Whole design rests on untested code | Do a live dry run in Phase 0, before any new code. |
| R10 | Figma access or cost | Skill 1 slow or blocked | Fetch only the node named by the ticket. Cache the Figma extract by node version. |
| R11 | Skill 1 judging looks like root-cause guessing | Breaks the non-goal | Skill 1 says "does not match source", never "caused by". |
| R12 | Mock not active on one platform | Looks like a UI diff | Preflight gate in Phase 1. Run is `BLOCKED` if the mock is off anywhere. |
| R13 | Mixed verdicts (cached region from run A, fresh from run B) | Confusing report | Each region carries its own run id, build and date. Report groups by origin. |
| R14 | Scope creep into fonts, zoom, padding rules | Phase 0 never ends | Those stay out of the cache schema. Listed as non-goals. |
| R15 | The page grows into a big front-end project | Hackweek time lost on UI polish | One self-contained file, no framework, no build step. Add one panel per phase. Panel order is fixed by section 3A. |
| R16 | Notes lost (browser cleared, different machine, page moved) | QA re-types decisions, PM asked twice | Export decisions to `decisions.json` and read it back next run. Show an "unsaved changes" marker. Local-server alternative is in decision 8. |
| R17 | Mandatory page fails on one bad input (missing screenshot, huge traffic file) | Whole run fails, no result at all | Fail on a missing page, not on a missing panel. A panel with a problem shows an error box and the rest of the page still renders. |
| R18 | Page and `report.md` drift apart | QA sees one verdict, Jira shows another | Both are built from one `report-data.json`. A test compares verdict counts in both. |

---

## 7. Proposed scope for Hackweek

Build Phases 0–4. Show Phases 5–6 as the roadmap.

Reason: Phases 0–4 deliver visible value without a cache (less noise, mapping vs UI split, evidence, source-based verdicts). The cache only pays off once the data is deterministic and the schema is stable.

**Alternative (if the demo must show caching):** Phases 0, 1, 3 and 5 with the interim traffic-first compare. It demos the "tiny checkout change" story but skips the measured UI comparison.

**[confirm]** which of the two.

---

## 8. What changes in the repo

| Area | Change |
|---|---|
| `SKILL.md` | Splits into two skills (correctness, compare) plus a shared intake. Keeps old entry point working. |
| `scripts/adit_parity/results.py` | Versioned schema, new verdicts, region records. |
| `scripts/adit_parity/` (new) | `mock.py` (adapter boundary), `traffic.py`, `structure.py`, `cache.py`, `sources.py` (Figma, API spec, URLs), `decisions.py` (PM log). |
| `scripts/adit_parity/render_html.py` | Becomes the primary renderer. Builds the run page (all panels in section 3A) and the runs home page from `report-data.json`. Run fails if it cannot produce the page. |
| `scripts/adit_parity/render_md.py`, `render_jira.py` | Become derived and short. Read the same `report-data.json`. |
| `scripts/adit_parity/report_data.py` (new) | Builds and validates `report-data.json`. |
| `defaults/allowed_differences.md` | Blanket spacing allowance replaced by explicit measured tolerances. |
| `docs/` | Region schema, architecture diagram redrawn for two skills, verdict reference. |
| `tests/` | Planted-bug fixtures (one mapping, one UI), cache stale/hit/miss tests, old `results.json` still reads. |
| `examples/sample-run/` | Regenerated with the new report shape. |

---

## 9. Decisions needed

1. Did the 2026-12-01 meeting settle the section 2 conflict? **[confirm]**
2. Hackweek scope: Phases 0–4, or the cache-first alternative?
3. Source precedence when Figma and API spec disagree. Proposed: never auto-resolve, QA decides.
4. Cache store: local per machine, or shared? (Shared helps teams, raises R1.) Proposed: local first.
5. Cache TTL, and the token-saving target for Phase 5.
6. Interception mechanism per platform (Jalu).
7. Which mocker, and who owns the marker-value convention (Yusuf).
8. Notes persistence: browser storage plus Export decisions (proposed), or a small local server that writes notes directly?
9. Page review: QA signs off on the panel layout (section 3A) before Phase 4 builds the full Compare panel.

---

## 10. Not checked

- Android helpers, a full 3-platform run and Jira posting are untested live (from the repo README).
- Owners and the meeting outcome come from the 2026-12-01 session, not from a direct source.
- No numbers for current token cost exist yet. Capture a baseline before Phase 5.

---

## 11. Implementation status (2026-12-02)

Phases 0 to 4 are built, tested (256 unit tests) and pushed, each after an audit and review pass. Phases 5 and 6 (cache) are not started.

| Phase | What exists | Commit |
|---|---|---|
| 0 | `docs/schema`, `report-data.json`, mandatory `report/index.html`, runs home page, light/dark toggle | 7cfa75a |
| 1 | mock check per platform with timeout, preflight gate, stable `MK-` markers, `preflight.json` into the report | 46a7da8 |
| 2 | `ingest`, `analyze` (MAPPING, DATA, UI), tolerances, Data panel, measures | 363b80a |
| 3 | platform picker, `sources.json`, `correctness`, Region diagram and Sources panels, `skills/platform-correctness` | 0fc1713 |
| 4 | `compare`, `decisions.json`, outcome table, Notes and decisions panel, decision log, `skills/platform-compare` | see git log |

Changes from this plan, and why:
- A third difference class, `DATA`, was added: a marker missing from the API response means the mock did not apply, so it is not a UI or mapping bug. The step is `BLOCKED`.
- `BLIND MATCH` was added next to `BLIND DIFF`: no source and no difference is still low confidence, not a match.
- A source region is judged only on screens where it appears, or on steps listed in its `steps`, so unrelated screens do not report it as missing.
- A decision signature includes the found and expected values: accepting "found 44" does not accept a later "found 20".
- `report.md` is a short summary. Steps with no difference are one line.
- Capture is not built. `ingest` accepts traffic and structure files from whatever captures them (decision 6 for Jalu).

Not verified: a live three-platform run on real devices or simulators (no capture tool exists yet, and the Android helpers were already unchecked), the localStorage restore path in a browser that allows storage, and Jira posting.

