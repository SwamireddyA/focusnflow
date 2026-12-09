# Requirement-to-evidence matrix

Status as observed on **2026-12-08**. `Local` means the isolated `demo-focusnflow` Firebase Local Emulator Suite, not the production Firebase project. `CI` means GitHub Actions run [48045880910](https://github.com/SwamireddyA/focusnflow/actions/runs/48045880910) at head `d8c8ff6`, five jobs passed; later changes require a new run. Source interpretation and submission details are in [SUBMISSION_AND_PRESENTATION.md](../SUBMISSION_AND_PRESENTATION.md).

| Requirement | Implementation and reproducible check | Observed acceptance evidence | Still open |
| --- | --- | --- | --- |
| Campus Auth/profile | `lib/features/auth`, `lib/features/profile`, `firestore.rules`, CI Flutter/rules/full-stack jobs | Two disposable verified `example.edu` accounts sequentially used the Android app; live Email/Password and Google providers enabled in console | Real verified `.edu`, Google sign-in, reset, live account cleanup |
| Firestore schema/access | `firestore.rules`, `firestore.indexes.json`, `tests/rules`, full-stack tests | CI rules passed; console shows two enabled composite indexes and published rules | Live adversarial read/write with real accounts |
| Rooms and map | `lib/features/campus`, `functions/campus_logic.py`; room capacity full-stack/transaction tests | Android local check-in and fresh/stale status, official GSU map link in code; [room screenshot](room-availability-emulator.png) | Verified campus room data, map launch observation, simultaneous occupancy race on devices |
| Groups and deletion | `functions/main.py`, `functions/campus_logic.py`; group transaction tests | Android local create/join and owner-confirmed deletion success; emulator tests cover owner denial/cleanup and interrupted retry | All concurrent writes, race/failure paths on devices and live deployment |
| Group chat/offline/deleted | Firestore rules, `LiveChatScreen`; CI rules/full-stack jobs | Android send/soft-delete, second account saw placeholder; one-device offline restart and server 0→1 after reconnect; [message screenshot](offline-message-emulator.png) | Contention ordering and revocation during offline queue; local two-device receipt was observed |
| Sessions/common availability | `campus_action`, `group_availability`, integrated emulator tests | Sequential second account accepted a proposed session; three shared windows displayed; conflict/revision/trigger tests in CI | Two-device revision observed locally; alert delivery, time-zone mismatch and real push remain open |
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
| APK/distribution | [Public prerelease](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/app-release.apk), [FREE_DEMO](../FREE_DEMO.md) | Signed-out download SHA-256 and v2 signature verified; compatible re-signed copy installed on existing AVD | Clean raw asset install and sign-in screen observed; authenticated workflow, demo-only debug signing and local suite limitations remain |
| Submission/presentation | [Submission checklist](../SUBMISSION_AND_PRESENTATION.md) | Evidence pack and repository prepared | PPT, 20–25 minute video, both iCollege URL entries and signed-out access to all artifacts |

Do not turn an open item into a passing claim without recording the environment, commit/artifact, steps, expected/actual result, and a privacy-safe screenshot or log. A green CI run does not establish a live service or a simultaneous-device behavior.

## December 8 two-device evidence update

See the [observed results and screenshots](HANDOFF.md#two-device-local-emulator-observation-december-8) for local group joining, message receipt, timer start/pause, session revision and sequential occupancy to 2/2. Competing capacity and membership requests passed direct Firestore emulator transaction tests; two-device racing, drift, live services and push delivery remain unverified. Earlier statements that two-device behavior was entirely untested are superseded by these specific observations.

## December 9 notification recovery status

| Requirement | Expected | Observed | Remaining |
| --- | --- | --- | --- |
| Pre-queue interruption | Recent surviving source can create one queue record during scheduled reconciliation | Injected failure followed by repeated real Firestore-emulator reconciliation left one pending marker; unit tests cover bounded scans and duplicates | Index deployment, scheduled execution and live FCM unverified; bounded-loss cases are detailed in [HANDOFF](HANDOFF.md#notification-recovery-update--december-9) |
| Recipient safety and retry | Removed members do not receive a queued send; stale tokens are cleaned and transient failures retried | Mock-based partial failure and removed-member/stale-token tests passed | Live push, concurrent membership change during a send, duplicates after acceptance |
| Local integration | All four services exercise callables and triggers | Three of three full-stack cases passed locally via `scripts/run_local_fullstack_macos.sh` (Python 3.11.15, Firestore 8084), repeated on consecutive runs. The earlier account-deletion reset was a macOS ObjC `fork()` abort in the gunicorn worker, not a Python 3.14 fault and not a code defect; it reproduces on 3.11 and 3.14 and disappears on the non-forking server | Re-run on CI Python 3.12; no final-head green result yet. Live Functions/Storage/FCM still unverified |
