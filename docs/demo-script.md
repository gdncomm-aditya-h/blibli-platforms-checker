# Demo script (5 minutes)

## Before the session

- [ ] Pick a flow of about six steps that already shows one difference between the platforms in the builds you have (wording, a missing element or a different value). Put it in a ticket or a steps file.
- [ ] Have the `.ipa`/`.app` (simulator build) and `.apk` ready, and the paths in `config.json`.
- [ ] Boot the iOS simulator and the Android emulator. Name them in `config.json` (`ios.simulator`, `android.device`).
- [ ] Sign in on all three platforms with the same test account (the skill pauses for this, but do it ahead to save time).
- [ ] Optional: start T-raffic and set up the proxy and certificate on each platform (README, "T-raffic"), so the recommendation section shows the same items everywhere. Without it that section is marked not value-compared.
- [ ] Rehearse twice. A run should take under two minutes.
- [ ] For the sources part: a ticket with a Figma node and an API field, in `sources.json`, and a mock (or the sample files from `examples/sample-run`) so a marker value shows up in the Data panel.
- [ ] Keep the best run as the fallback: its run folder and a screen recording.

## Talk track

1. (30s) The problem: checking one flow on iOS, Android and web by hand, three times, and still missing differences.
2. (30s) Run `/adit-qa-feature-parity <KEY>`. Answer the first question (environment, for example `uatb`). Show the steps and page sections it extracted and confirm.
3. (90s) Show the three platforms being switched to the environment and driven (web as mweb). Point at preflight (artifacts found, devices chosen, mock status) and the sign-in pause.
4. (60s) Open `report/index.html`: the summary, the outcome per region (PLATFORM DIFF), then the step with the red DIFF and the screenshots side by side.
5. (45s) Show the Region diagram (regions coloured by verdict), the Data panel (a marker value in the wrong slot is a mapping bug) and the Sources panel (which Figma node or API spec each verdict was judged against).
6. (30s) Decide on one difference in the Notes and decisions panel, export `decisions.json`, and show that the next run does not raise it again. Show the runs home page.
7. (30s) Close: one ticket in, a verdict out, with evidence and sources. Installs with one `gh repo clone`.

## If something breaks

Say so, switch to the fallback run folder, and open its `report/index.html`. The report and the story are the same.
