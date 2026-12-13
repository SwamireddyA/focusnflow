# FocusNFlow: Campus Study Organizer

Flutter + Firebase campus study organizer with reported room availability, course groups, a shared focus timer, and an AI study planner. Shared workflows have been demonstrated with local emulators; live Functions and Storage are not deployed.

**Team:** Swamireddy Ailuri (SwamireddyA) · Gowtham Revanur (Grevanur) · Graduate track
**Firebase project:** `focusnflow-gsu-gr-2026` · Android package `edu.gsu.focusnflow`
**Final deliverables:** [Corrected final presentation](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/FocusNFlow-Final-Demo-Corrected.pptx) and [recording demo APK (local emulators, Firestore 8086)](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/FocusNFlow-emulator-8086-fixed-debug.apk). The recording APK is debug-signed, requires local Firebase emulators and prepared demo data, and includes a local group-dialog fix not yet in main or CI. The video link must be supplied separately. The [Android emulator demo APK](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/app-release.apk) is available as a clearly labeled prerelease; it requires the [local setup](docs/FREE_DEMO.md) with Firestore on port 8082 and a clean Android emulator installation. Firestore rules and indexes are deployed, but the current Spark plan blocks live Functions and Storage; the app has not passed the complete submission checklist.

**Presentation handoff:** [Evidence folder](docs/evidence/README.md), including the [fact sheet](docs/evidence/HANDOFF.md), [acceptance matrix](docs/evidence/ACCEPTANCE_MATRIX.md), privacy-safe screenshots and copied synthetic result CSVs. The folder separates local/CI observations from unverified live features for slide and script preparation.

## Status

| Area | State | Owner |
| --- | --- | --- |
| App shell: 4 tabs (go_router), theme, Firebase init | Done | Gowtham |
| Sign-in (.edu only, email verification, Google), onboarding, profile (F1) | Done, Firebase-backed | Swamireddy |
| AI study planner + offline basic plan (F7), CP-SAT optimizer (Master's) | Done: Cloud Function + Plan tab | Swamireddy |
| Shared focus timer (F6, Must-Solve C4) | Done: Cloud Function + screen, opened from a group chat | Swamireddy |
| Security rules + emulator tests, CI | Done | Swamireddy |
| Rooms and occupancy (F2), groups (F3), chat (F4), sessions + FCM (F5) | Firebase-backed implementation; deployment and multi-device verification required | Gowtham |
| Storage, Analytics, Crashlytics, Remote Config, APK | Client integration added; console setup, deployment, device testing and release verification remain | Gowtham |

Room check-ins and membership changes are implemented as transactional Cloud Functions but are not deployed. Messages and sessions stream from Firestore; bounded reconciliation can recover recent surviving notification source records, but events can still be lost outside its limits or duplicated after an accepted send. Sample room records are illustrative and must not be represented as verified live campus data. Deploy and test with real accounts before presenting shared features. See [readiness and verification](docs/READINESS.md) for remaining gaps and evidence.

**Free demonstration:** [Run the isolated Auth, Firestore, Functions and Storage emulators](docs/FREE_DEMO.md) with disposable verified `example.edu` accounts. An orange banner distinguishes this build from the live Firebase project. The emulator flow tests server actions and three Firestore triggers, but it does not prove live FCM, Analytics or Crashlytics behavior. This is the path for the current Spark-only decision; no billing upgrade is required to run it locally.

**Android evidence:** The `02f69d0` CI demo APK passed all five jobs, its raw signature verified, and an offline copy re-signed with the emulator's existing debug certificate installed on Android API 37 without clearing app data. [Disposable-account screenshots](docs/evidence/README.md) show a scheduled smart plan, fresh and stale room reports, an accepted group session, a deleted-message placeholder, and common availability. A disposable group was created and owner-deleted through the UI. A subsequent all-green `b9a579a` port-8083 APK also showed private-file upload/download and a one-device offline message queue/restart/reconnect in the local suite. Two active Android emulators subsequently demonstrated message receipt, timer start/pause, a session revision and sequential room occupancy in the local suite; details and limits are in the evidence handoff. None of these proves live Firebase behavior. See [readiness and verification](docs/READINESS.md) for the exact hashes and limits.

## Repository layout

| Path | What | Owner |
| --- | --- | --- |
| `lib/main.dart`, `lib/features/campus/` | App shell and Firebase-backed Spaces, Groups, Chat and sessions | Gowtham |
| `lib/features/auth`, `profile`, `core` | Sign-in, auth gate, onboarding, profile (F1) | Swamireddy |
| `lib/features/planner` | Tasks, Plan tab, offline basic plan (F7) | Swamireddy |
| `lib/features/timer` | Shared focus timer (F6) | Swamireddy |
| `functions/` | Python Cloud Functions `generate_plan`, `timer_action`; planner package | Swamireddy |
| `eval/` | Synthetic dataset, evaluation harness, results | Swamireddy |
| `firestore.rules`, `storage.rules`, `tests/rules` | Security rules + emulator tests | Swamireddy |
| `docs/` | Architecture, security, evaluation, ownership notes | Both |
| `FocusNFlow-wireframes/` | Round 1 wireframes | Both |

## Setup

Prerequisites: Flutter (stable), Python 3.12, Node 20, Java 21, Firebase CLI (`npm i -g firebase-tools`).

```bash
git clone https://github.com/SwamireddyA/focusnflow && cd focusnflow
flutter pub get
firebase login
firebase use default            # focusnflow-gsu-gr-2026 (from .firebaserc)
```

Firebase console (project owner):
1. **Authentication:** Email/Password and Google are enabled. The Android app has SHA-1 and SHA-256 for its current debug-signing key; refresh the client configuration and rebuild, then verify sign-in with permitted accounts.
2. **Firestore:** the default Standard database exists in `nam5`; rules and indexes were deployed on December 6, 2026, and the composite indexes reported READY on December 7. Verify rules with real accounts.
3. **Remote Config:** published version 1 contains `planner_mode` = `optimizer` (verified by CLI on December 7). A client fetch and change to `heuristic` then back still need an actual device walkthrough.
4. **Blaze plan:** the owner chose to remain on Spark. Functions and Storage require a billing-enabled plan in this console, so the commands below cannot complete yet. Review pricing, budgets and billing before changing that decision; actual costs are not guaranteed to be zero.

```bash
firebase deploy --only firestore --project focusnflow-gsu-gr-2026  # already deployed; rerun after rule/index edits
# Only after Blaze is explicitly approved and enabled:
firebase deploy --only storage --project focusnflow-gsu-gr-2026
firebase deploy --only functions --project focusnflow-gsu-gr-2026
```
Storage rules consult Firestore for account-deletion markers. Firebase may ask the project owner to grant the Rules service agent access to Firestore when deploying these rules. Functions also require permission to remove the app's private Storage files and Auth accounts. Inspect the project and billing before deployment.

Seed sample courses and rooms with application-default credentials (or add your own records in the console):
```bash
pip install firebase-admin
GOOGLE_CLOUD_PROJECT=focusnflow-gsu-gr-2026 python scripts/seed_demo.py
```
The script preserves existing records. The room names/capacities are examples; confirm them before use. On two verified .edu accounts, select the same course, create a group and join it from the second account.
The spaces screen opens [Georgia State's interactive campus map](https://map.concept3d.com/?id=1108#!ct/0), linked from the university's facilities site. Room cards are student check-in reports, not official map locations or verified university capacity figures.

## Run and test

```bash
flutter run -d <android-device-id>
flutter analyze
flutter test                            # widget + unit tests
pytest -q functions/tests               # planner, timer, deletion and adapter tests
npm install && npm run test:rules       # security rules on the Firestore emulator
npm run test:storage                    # Storage and Firestore emulators together
GCLOUD_PROJECT=demo-focusnflow npm run test:transactions # real Firestore emulator transactions
npm run test:full-stack             # authenticated callables, cleanup, three triggers on isolated emulators
python eval/run_eval.py 3               # full 3-way planner evaluation (about 5 minutes)
flutter build apk --release             # live-project client; Functions/Storage are unavailable on Spark
```

CI (`.github/workflows/ci.yml`) runs the full-stack emulator flow on Python 3.12 and builds a **debug-signed, emulator-mode** Android APK on Firestore port 8082 as a seven-day workflow artifact for pull requests. CI does not deploy Firebase or validate notifications and shared behavior on physical devices. This demo artifact connects only to local emulators and is not a live-project release APK.

The [free emulator walkthrough](docs/FREE_DEMO.md) was exercised with disposable accounts, including selected two-device cases; group deletion was also observed on a separate disposable group. Repeat it for the final recording and test any additional edge cases. Separately verify any required live Analytics, Crashlytics, Remote Config and FCM evidence if the course expects console output; do not describe the local emulator as a deployed service. Confirm actual Firebase costs and billing before enabling paid services.

## Docs

* [Architecture and trust boundaries](docs/ARCHITECTURE.md)
* [Security notes](docs/SECURITY.md)
* [Planner evaluation (FOC-G1, FOC-G2)](docs/evaluation.md)
* [Final submission and presentation checklist](docs/SUBMISSION_AND_PRESENTATION.md)
* [Free emulator demonstration](docs/FREE_DEMO.md)
* [Swamireddy's ownership notes](docs/OWNERSHIP_Swamireddy.md)
* [AI usage log](AI_Usage_Log.md)
