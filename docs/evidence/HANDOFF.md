# FocusNFlow evidence handoff for slides and demo planning

**Checked 2026-12-08.** This folder is the evidence input, not a slide deck or a recorded demonstration. Use the repository's [submission checklist](../SUBMISSION_AND_PRESENTATION.md) for the deadline, required presenter questions, and two iCollege URL entries. The official GSU site did not resolve during this final check; that checklist was transcribed from the official pages on December 6. Reopen the official pages before final submission if they become reachable.

## Project and reproducibility

- Graduate-track Flutter/Firebase campus study organizer. Team: **Swamireddy Ailuri** and **Gowtham Revanur**. Repository: <https://github.com/SwamireddyA/focusnflow>. PR: <https://github.com/SwamireddyA/focusnflow/pull/3> (draft at this check).
- Tested PR head before this update: `27cc8f6da7caf794e225f130f4be75d5e98a95fa`; [GitHub Actions run 48009065277](https://github.com/SwamireddyA/focusnflow/actions/runs/48009065277) completed with **five successful jobs**: Flutter analysis/tests; Python planner/functions; Firestore and Storage rules plus transactions; integrated Auth/Firestore/Functions/Storage emulator; two Android emulator APK builds. Any later commit needs its own CI result recorded before quoting a new head.
- Reproduce tests with `flutter analyze --no-fatal-infos`, `flutter test`, `npm run test:rules`, `npm run test:storage`, `GCLOUD_PROJECT=demo-focusnflow npm run test:transactions`, and `npm run test:full-stack` following [FREE_DEMO.md](../FREE_DEMO.md). The Python suite runs in CI with Python 3.12. [Evaluation method](../evaluation.md) and `eval/run_eval.py` explain the fixed synthetic seeds.
- [Public emulator-only APK](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/app-release.apk) is a prerelease from code `02f69d0`, configured for local Firestore port **8082**. A signed-out command-line download on December 8 returned **57,405,710 bytes**, SHA-256 `965a07f92a5219dac3413b36d19b49fd473eaf68d6a5a7d5253881731ee052db`; Android `apksigner verify` reported a valid v2 signature. This is a raw CI debug-signed APK, **not** the newer 8083 build or a live Firebase release. It needs a clean AVD or a matching certificate and all four local services; the handoff reports a clean install and launch on emulator-5556; [sign-in screenshot](clean-install-emulator.png). Authenticated workflows on this port-8082 asset remain unverified. The newer 8083 APK was installed as an offline re-signed copy on the existing Android 17 AVD; the raw 8083 CI artifact is short-lived.

## Recommended slide evidence (cite file and limit)

| Topic | Exact evidence | Safe statement | Do not claim |
| --- | --- | --- | --- |
| App entry | [android-demo-signin.png](android-demo-signin.png) | Android emulator launched the demo-mode sign-in screen. | A real GSU account signed in. |
| Planner / FOC-G1 | [smart-plan-emulator.png](smart-plan-emulator.png), [summary.csv](data/summary.csv), [evaluation](../evaluation.md) | One disposable task was scheduled after future availability was added; synthetic optimizer feasibility 59.5%, heuristic 53.5%, baseline 10.5% on 200 normal personas. | Better real-student outcomes, or lower deadline risk than baseline. |
| Challenge / FOC-G2 | [edge_cases.csv](data/edge_cases.csv), [evaluation](../evaluation.md) case C5 | The modeled 13 h finals-week load exceeds the 12 h two-day cap; optimizer reports 1 h unscheduled and zero modeled recovery violations. | Medical validity for the 6 h cap or 90-minute break. |
| Rooms | [room-availability-emulator.png](room-availability-emulator.png) | An illustrative lounge's recent report showed Available and an older report showed Stale. | Verified campus room inventory, reservations, or physical occupancy. |
| Groups and sessions | [group-session-message-emulator.png](group-session-message-emulator.png), [common-availability-emulator.png](common-availability-emulator.png) | Sequential disposable accounts on one AVD joined a group, accepted a session and displayed three shared one-hour windows; deleted content was replaced by a placeholder. | Push notification delivery or measured synchronization drift. |
| Private files | [private-file-emulator.png](private-file-emulator.png), [READINESS](../READINESS.md) | One Android emulator uploaded/downloaded a public demo PNG; downloaded SHA-256 matched source; another local account's Storage read was denied. | Live Firebase Storage, all upload failures, or content-byte validation. |
| Offline message | [offline-message-emulator.png](offline-message-emulator.png), [READINESS](../READINESS.md) | While Wi-Fi and mobile data were disabled the server had zero matching messages; the local message survived force stop/relaunch and appeared once at the server after reconnect. | Guaranteed exactly-once delivery or a second-device receipt. |
| Trust boundary | [architecture](../ARCHITECTURE.md), [security](../SECURITY.md), [rules](../../firestore.rules), [Functions](../../functions/main.py) | Client access is restricted by rules; server callables own group membership, occupancy, planner output and timer state in the local suite. | Deployed callables on the Spark project. |

The screenshots contain disposable local data and an **EMULATOR DEMO** banner. They do not include account passwords, tokens, service credentials, private files or real student data. Full per-scenario CSVs remain in `eval/results/per_scenario.csv`; the three small copied CSVs in `data/` are unchanged copies from the evaluation results. The five-case estimate check reported **1.40 h MAE** for the course-history median versus **0.80 h** for the difficulty default. Keep this unfavorable result.

## Live Firebase state observed in console on December 8

| Service | Observation | Presentation label |
| --- | --- | --- |
| Authentication | Email/Password and Google providers **Enabled**. Disposable Android authentication was against local Auth, not these live providers. | Configured, live sign-in unverified. |
| Firestore | Default database exists; manual indexes for `studySessions` (collection group) and `tasks` (collection) both showed **Enabled**. Rules tab displayed the published December 6 version with `.edu` and verified-email checks. | Deployed configuration; live authorized read/write not freshly exercised. |
| Functions | Console displayed **“Functions requires a billing account (Blaze)”** on Spark. | Local Functions emulator only; no live deployment. |
| Storage | Console displayed **“Storage requires a billing account (Blaze)”** on Spark. | Local Storage emulator only; no live bucket. |
| Remote Config | Previously verified CLI export of published version 1 with `planner_mode=optimizer`. The open console tab still showed a stale draft/version-0 state and no recent fetch data. | Published parameter; client fetch/toggle unverified. |
| Analytics | Console showed **Enable Google Analytics**. | Disabled; no live dashboard funnel. |
| Messaging / Crashlytics | Client/Functions code and local queue tests exist; no observed FCM push, console crash report, or symbolicated stack. | Unverified live behaviors. |

The owner declined a paid Blaze upgrade. Do not initiate billing or assert that free emulators are a live substitute. The local Firebase CLI could not complete a fresh authenticated `functions:list`/`firestore:indexes` request in this session; the listed console observations are direct UI checks.

## What still requires human/demo evidence

1. Repeat two-device tests for simultaneous competing membership and occupancy requests, timer drift, reconnect behavior, and session conflict. The observations below cover sequential operations with both devices active; they do not prove race handling.
2. Complete an authenticated walkthrough using the published port-8082 APK and a matching local suite. Its clean install and sign-in screen were observed, but its authenticated workflows were not.
3. Live provider sign-in with a permitted verified `.edu` identity; password reset; actual Analytics dashboard funnel, Remote Config client toggle, Crashlytics report, FCM notification and deep link. Functions/Storage live deployment remains blocked on Spark under the no-paid decision.
4. Swamireddy is assigned FOC-G1, FOC-G2 and GR-07 (testing); Gowtham is assigned GR-03 (Firebase/reliability). Each must personally review and accept the assignment and explain their own work. Slide numbers and timestamps remain blank until created and recorded.
5. Create the PowerPoint and 20–25 minute video, check links while signed out, and submit **both** iCollege URLs. The code repository link alone does not satisfy the assignment submission instructions.

For slide generation, use this file and the linked source material as facts; distinguish **local emulator**, **CI**, **published Firebase configuration**, and **unverified live behavior** on every relevant slide. Leave a visible evidence/limitations slide. Ask the presenters to review the assigned questions and provide their own explanations rather than inventing their statements.

## Two-device local emulator observation, December 8

Both Android emulators used the 8084 CI APK from `27cc8f6` against isolated `demo-focusnflow` Auth 9099, Functions 5001, Firestore 8084 and Storage 9199. The first used a locally re-signed compatible copy without clearing data; the second used the raw CI APK. Fresh disposable verified emulator-only users enrolled in CSC6360. Screenshots contain synthetic content only.

| Action and expected result | Observed result | Evidence and limit |
| --- | --- | --- |
| Create a group on device A; join on device B | B discovered and joined; A displayed 2/6 members. | Sequential actions while both devices were active. |
| Send message A to B | B displayed `HelloFromDeviceA`. | [Receipt](two-device-message.png); no latency measurement or FCM claim. |
| Start timer A; pause B | B displayed running timer; A displayed paused for everyone after B paused. | [Running](two-device-timer-running.png), [paused](two-device-timer-paused.png); no measured drift or simultaneous action. |
| Propose Dec 9, revise to Dec 10 on A | B displayed Dec 10 16:30 and Accept. | [Revised session](two-device-session-revision.png); competing revisions untested. |
| Check both accounts into two-seat demo room | A showed Full, 2/2 after sequential check-ins. | [Occupancy](two-device-occupancy.png); no successful competing last-seat race or third-user denial observed. |

The attempted concurrent occupancy tap did not operate both app screens and is not a valid race test. Reopening B initially showed cached 0/2 before refresh; no synchronization latency was measured. The official assignment host again failed DNS on this check.

## Presenter assignments (subject to personal review)

| Question | Assigned presenter | Evidence to review | Slide | Video timestamp |
| --- | --- | --- | --- | --- |
| FOC-G1 | Swamireddy | [evaluation](../evaluation.md), [summary](data/summary.csv) |  |  |
| FOC-G2 | Swamireddy | [evaluation](../evaluation.md), [edge cases](data/edge_cases.csv) |  |  |
| GR-07 testing | Swamireddy | [CI](https://github.com/SwamireddyA/focusnflow/actions/runs/48045880910), [acceptance matrix](ACCEPTANCE_MATRIX.md) |  |  |
| GR-03 Firebase/reliability | Gowtham | [architecture](../ARCHITECTURE.md), [security](../SECURITY.md), local/live table above |  |  |

On December 8, a fresh signed-out download of the public 8082 APK matched SHA-256 `965a07f92a5219dac3413b36d19b49fd473eaf68d6a5a7d5253881731ee052db`, passed v2 signature verification and clean-installed and launched to sign-in on disposable emulator-5556. [Fresh screenshot](clean-install-emulator-current.png). This does not demonstrate authenticated use of that APK.

At code base `d8c8ff6` plus the new transaction test in this update, Firestore emulator v1.19.8 on localhost:8084 with Python 3.14 ran `functions/tests/test_firestore_emulator.py`: **4 passed**. Two concurrent threads competed to join the last group place: one succeeded and membership stayed at two. Two threads competed to check into the last seat: one succeeded and final occupancy and check-in count both remained one. The suite also verified non-owner deletion denial and recovery after an injected deletion interruption. These are direct callable-handler tests against the Firestore emulator, not two simultaneous Android UI actions or live production behavior. Timer drift remains unmeasured: previous snapshots were taken at different times rather than a common timestamp; a controlled simultaneous capture or clock-offset measurement is needed.

## Notification recovery update — December 9

`functions/main.py` now scans surviving messages and study sessions from the last 24 hours (no earlier than 2026-12-09 00:00 UTC), with at most 200 newest records per event type per run. Trigger and reconciliation derive the same deterministic key from source path and event type; revisions also use their update timestamp. Queue creation is idempotent, and delivery rechecks current group membership and registered tokens. The scheduled worker runs every five minutes when deployed. Required collection-group indexes are in `firestore.indexes.json` but have **not** been deployed.

Recovery is bounded: deleted source documents, overwritten intermediate session revisions, records beyond the 24-hour window or outside the newest 200 per query, a scheduler outage, disabled or missing indexes, and persistent errors can still lose notifications. Recovery uses current membership; a new member could receive a delayed generic alert about an earlier event. Existing old event-ID queue markers are not compatible with the new keys, so a deployment over prior live traffic could re-notify already-notified records. The reconciliation floor is therefore settable per rollout through `FNF_RECONCILE_START`, clamped so it can never move earlier than the `v2:` scheme's start and falling back to the build-time default on an unusable value; the procedure, verification and rollback are in [DEPLOYMENT_CUTOVER.md](../DEPLOYMENT_CUTOVER.md). Because Functions were never deployed, the replay window is currently empty. FCM delivery can still duplicate if a worker dies after FCM accepts a send. Exactly-once delivery is not guaranteed. No live Functions or FCM verification is claimed.

Local evidence: notification unit tests cover injected pre-queue interruption, duplicate recovery, bounded scans, partial send retry, removed-member filtering and unregistered-token cleanup; a Firestore emulator test injected the pre-queue interruption and verified one persistent pending marker after repeated recovery. Five Firestore transaction/recovery cases passed. Flutter analysis exited 0 with informational findings and 22 tests passed. The synthetic evaluation completed 720 runs; the previously reported unfavorable baseline and history-estimate findings remain. Firestore rules passed 20 and Storage rules passed 3. All **three** integrated local cases now pass on this working tree, reproduced on consecutive runs with `functions/venv` on Python 3.11.15 and Firestore on port 8084. An earlier run passed only two: account deletion returned ECONNRESET because the forked gunicorn worker that functions-framework starts aborts on macOS Objective-C fork safety (`+[NSMutableString initialize] may have been in progress in another thread when fork() was called`) during the Storage Admin SDK call in `purge_account`, after which gunicorn reports `Worker ... was sent SIGKILL`. The earlier attribution to Python 3.14 was **incorrect**: the crash reproduces identically with `functions/venv` on Python 3.11.15 and on 3.14.4, and the same Storage call succeeds in an ordinary non-forked process, so neither the deletion logic nor the bucket name is at fault. `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` only suppresses the abort message; the worker still dies. Serving through the non-forking Flask development server (`functions-framework --debug`) makes the case pass. `scripts/run_local_fullstack_macos.sh` applies both local workarounds inside the git-ignored `functions/venv` — the `python3.12` binary name the Firebase CLI requires for runtime discovery, and the non-forking server — and changes no product code. Linux CI has no Objective-C runtime and was never affected by this crash, but CI uses Python 3.12 and must still be checked on the exact commit. The official assignment host again failed DNS on December 9.

A read-only Firebase CLI check on December 9 returned two existing composite index definitions and Remote Config template version 1. It did not establish the state of the newly added reconciliation field overrides or an in-app fetch; no new indexes were deployed. Firebase Console access was unavailable, so provider, Analytics, Functions, Storage, FCM and Crashlytics state was not freshly rechecked.
