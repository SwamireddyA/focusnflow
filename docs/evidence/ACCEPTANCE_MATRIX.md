# Requirement-to-evidence matrix

Status as observed on **2026-12-08**. `Local` means the isolated `demo-focusnflow` Firebase Local Emulator Suite, not the production Firebase project. `CI` means GitHub Actions run [47998819400](https://github.com/SwamireddyA/focusnflow/actions/runs/47998819400) at head `b1f2c67`, five jobs passed. Source interpretation and submission details are in [SUBMISSION_AND_PRESENTATION.md](../SUBMISSION_AND_PRESENTATION.md).

| Requirement | Implementation and reproducible check | Observed acceptance evidence | Still open |
| --- | --- | --- | --- |
| Campus Auth/profile | `lib/features/auth`, `lib/features/profile`, `firestore.rules`, CI Flutter/rules/full-stack jobs | Two disposable verified `example.edu` accounts sequentially used the Android app; live Email/Password and Google providers enabled in console | Real verified `.edu`, Google sign-in, reset, live account cleanup |
| Firestore schema/access | `firestore.rules`, `firestore.indexes.json`, `tests/rules`, full-stack tests | CI rules passed; console shows two enabled composite indexes and published rules | Live adversarial read/write with real accounts |
| Rooms and map | `lib/features/campus`, `functions/campus_logic.py`; room capacity full-stack/transaction tests | Android local check-in and fresh/stale status, official GSU map link in code; [room screenshot](room-availability-emulator.png) | Verified campus room data, map launch observation, simultaneous occupancy race on devices |
| Groups and deletion | `functions/main.py`, `functions/campus_logic.py`; group transaction tests | Android local create/join and owner-confirmed deletion success; emulator tests cover owner denial/cleanup and interrupted retry | All concurrent writes, race/failure paths on devices and live deployment |
| Group chat/offline/deleted | Firestore rules, `LiveChatScreen`; CI rules/full-stack jobs | Android send/soft-delete, second account saw placeholder; one-device offline restart and server 0→1 after reconnect; [message screenshot](offline-message-emulator.png) | Simultaneous recipient delivery, contention ordering, revocation during offline queue |
| Sessions/common availability | `campus_action`, `group_availability`, integrated emulator tests | Sequential second account accepted a proposed session; three shared windows displayed; conflict/revision/trigger tests in CI | Two-device revision/alert, time-zone mismatch and real push |
| Shared timer | `timer_action`, `functions/timer_logic.py`, CI tests | Android local start/pause/relaunch and second account's paused state, server transaction tests | Simultaneous cross-device drift/reconnect measurement |
| Featured AI + Master's planner | `functions/planner`, `lib/features/planner`, `eval/run_eval.py`; CI Python/eval smoke | One Android feasible plan and past-only unscheduled case; 720 synthetic runs, [summary](data/summary.csv), [edge cases](data/edge_cases.csv) | Real-student evaluation, live Functions, full adapter/time-zone/end-to-end cases |
| Master's personalization | Course-history estimate, group-title ranking, curated GSU links and room preference code/tests | Deterministic tests and synthetic five-case history error check | Measured resource/group relevance; history heuristic is worse than default on five-case set |
| Storage | `storage.rules`, `tests/storage`, private-file UI | CI rules; local Android upload/download byte hash match and direct cross-account denial; [screenshot](private-file-emulator.png) | Live bucket on Spark, upload failure/progress, metadata spoofing/content validation |
| FCM | `lib/features/notifications`, queued trigger/retry code and tests | Local trigger queue records from three events in integrated tests | Actual FCM delivery, deep links, duplicates, partial failures, scheduled worker |
| Functions | Python callable and Firestore triggers in `functions/main.py`; integrated CI | Local callables and message/session/revision trigger queues observed | Console requires Blaze, not deployed; no live triggers |
| Remote Config | Client `planner_mode` and published template v1 | Published value reported by prior CLI version export | No observed in-app fetch and toggle; console stale draft must not be mistaken for published state |
| Analytics | Client events | Console showed enable flow | Disabled; no dashboard funnel |
| Crashlytics | Client integration/test-crash control | No authenticated console report | Forced report/symbolication unverified |
| Security/ethics | [security](../SECURITY.md), [AI usage log](../../AI_Usage_Log.md), rules tests | CI and local negative cases; disposable data in screenshots | Team review/ownership and live adversarial cases |
| APK/distribution | [Public prerelease](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/app-release.apk), [FREE_DEMO](../FREE_DEMO.md) | Signed-out download SHA-256 and v2 signature verified; compatible re-signed copy installed on existing AVD | Clean AVD install of raw asset; demo-only debug signing, local suite required |
| Submission/presentation | [Submission checklist](../SUBMISSION_AND_PRESENTATION.md) | Evidence pack and repository prepared | PPT, 20–25 minute video, both iCollege URL entries and signed-out access to all artifacts |

Do not turn an open item into a passing claim without recording the environment, commit/artifact, steps, expected/actual result, and a privacy-safe screenshot or log. A green CI run does not establish a live service or a simultaneous-device behavior.

## December 8 two-device evidence update

See the [observed results and screenshots](HANDOFF.md#two-device-local-emulator-observation-december-8) for local group joining, message receipt, timer start/pause, session revision and sequential occupancy to 2/2. Competing capacity/membership requests, drift, live services and push delivery remain unverified. Earlier statements that two-device behavior was entirely untested are superseded by these specific observations.
