---
name: adit-platform-compare
description: Compare platforms (iOS, Android, web) for one ticket using the results of adit-platform-correctness. Use after the correctness step has run, when QA wants to know per screen region whether the platforms match, which platform is off, or whether they share the same defect, and to record PM decisions on differences. Command /adit-platform-compare <KEY>.
---

# adit-platform-compare (Skill 2)

Reads what `skills/platform-correctness` found. It does not drive the apps again. Helper scripts: `python3 <repo folder>/scripts/run.py <command>`. Data shapes: `docs/schema/README.md`.

## Rules

- Never decide why a difference exists, and never name a root cause.
- Never write a verdict yourself: `run.py compare` computes it.
- A region compared without a source of truth is `BLIND DIFF` or `BLIND MATCH` and is low confidence. Say so.
- Never record a PM decision for the PM. Only the exported `decisions.json` counts.

## 1. Check the input

`results.json` must have `correctness` on its steps (run `adit-platform-correctness` first). If it does not, stop and say so.

## 2. Compare

`run.py compare <run folder> --config config.json --decisions parity-runs/decisions.json`

| Skill 1 result for the region | Outcome |
|---|---|
| every platform `CORRECT` | `MATCH` |
| some `CORRECT`, some `INCORRECT-*` | `PLATFORM DIFF` on the incorrect platforms |
| every platform incorrect in the same way | `SHARED DEFECT` (not a match) |
| every platform incorrect in different ways | `PLATFORM DIFF` |
| a platform `BLOCKED` | `BLOCKED` |
| no usable source (`UNVERIFIABLE`) | `BLIND DIFF` or `BLIND MATCH`, low confidence |
| fewer than two platforms | `N/A` |

Differences that already have a decision in `decisions.json` are marked and are not raised again.

## 3. Report

`run.py report <run folder> --runs-root parity-runs`. The report page shows the outcome per region (Compare panel) and the Notes and decisions panel. Open `report/index.html` for the QA.

## 4. Decisions

Tell the QA to decide on each open difference in the Notes and decisions panel (`Accepted`, `Raise bug`, `Needs decision`, `Won't fix`) and press Export decisions. They save the file as `parity-runs/decisions.json`. The next run reads it.
