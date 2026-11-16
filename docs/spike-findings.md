# Day-one spike findings (2026-11-16)

| Key | Value | How checked |
|---|---|---|
| python_version | 3.9.6 | `python3 --version` (all modules need `from __future__ import annotations`) |
| ios_simulators_booted | 2 (slot-a, slot-c) | `xcrun simctl list devices booted`; config must name the simulator |
| adb | `/opt/homebrew/bin/adb`, no devices attached | `adb devices` |
| android_driver_ok | unverified | no emulator binary at `~/Library/Android/sdk/emulator` and no device; verify when an emulator is available |
| parallel | unverified, default `no` (run platforms in turn) | subagent tool access not tested; parallel is optional |
| web_screenshot_method | chrome-devtools `take_screenshot` with `filePath` | tool schema has `filePath` (saves PNG to disk) |
| ios_artifact_type | unverified | no `.ipa`, `.app` or `.apk` found under `~/Documents/work/repos` |
| jira_attach | yes | Atlassian `uploadAttachmentToJiraIssue` (two phases: `filePath` gives an upload command, then `fileId` attaches) |
| jira_comment_format | markdown (default) | `addOrEditJiraIssueComment` |

Open items for the owner: point the config at the real `.ipa`/`.apk`; start an Android emulator before the first real run.
