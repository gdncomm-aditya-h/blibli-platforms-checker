# Demo script (5 minutes)

## Before the session

- [ ] Pick a flow of about six steps that already shows one difference between the platforms in the builds you have (wording, a missing element or a different value). Put it in a ticket or a steps file.
- [ ] Have the `.ipa`/`.app` (simulator build) and `.apk` ready, and the paths in `config.json`.
- [ ] Boot the iOS simulator and the Android emulator. Name them in `config.json` (`ios.simulator`, `android.device`).
- [ ] Sign in on all three platforms with the same test account (the skill pauses for this, but do it ahead to save time).
- [ ] Rehearse twice. A run should take under two minutes.
- [ ] Keep the best run as the fallback: its run folder and a screen recording.

## Talk track

1. (30s) The problem: checking one flow on iOS, Android and web by hand, three times, and still missing differences.
2. (30s) Run `/adit-qa-feature-parity <KEY>`. Show the steps it extracted and confirm.
3. (90s) Show the three platforms being driven. Point at preflight (artifacts found, devices chosen) and the sign-in pause.
4. (60s) Open `report/index.html`: the summary pills, then the step with the red DIFF and the screenshots side by side.
5. (30s) Show `report.md` for agents and the Jira comment preview.
6. (30s) Close: one ticket in, a parity verdict out, with evidence. Installs with one `gh repo clone`.

## If something breaks

Say so, switch to the fallback run folder, and open its `report/index.html`. The report and the story are the same.
