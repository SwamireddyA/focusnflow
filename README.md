# FocusNFlow: Campus Study Organizer

Flutter + Firebase app with live study-space availability, course study groups, a shared focus timer, and an AI study planner that turns deadlines and free time into a feasible, balanced plan.

**Team:** Swamireddy Ailuri (SwamireddyA) · Gowtham Revanur (Grevanur) · Graduate track
**Firebase project:** `focusnflow-gsu-gr-2026` · Android package `edu.gsu.focusnflow`
**Final deliverables:** Add the team’s demo video, slide deck, and a tested APK link after they have been produced. The current build and Firebase deployment have not been verified against the complete submission checklist.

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

Room check-ins and membership changes are transactional Cloud Functions. Messages and sessions stream from Firestore; notification triggers are best effort and may be lost after a delivery attempt. Sample room records are illustrative and must not be represented as verified live campus data. Deploy and test with real accounts before presenting shared features. See [readiness and verification](docs/READINESS.md) for remaining gaps and evidence.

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
1. **Authentication:** enable Email/Password and Google.
2. **Firestore** and **Storage:** create them in production mode.
3. **Remote Config:** add `planner_mode` = `optimizer`.
4. **Blaze plan:** Cloud Functions need billing. Review current pricing, free-tier limits and budgets before enabling it; actual costs depend on usage and are not guaranteed to be zero.

```bash
firebase deploy --only firestore,storage   # rules + indexes
firebase deploy --only functions           # Python 3.12, us-east1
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
python eval/run_eval.py 3               # full 3-way planner evaluation (about 5 minutes)
flutter build apk --release             # APK for the GitHub Release
```

CI (`.github/workflows/ci.yml`) runs pytest, the rules tests and Flutter analyze/test on every push and pull request. CI does not deploy Firebase, produce a release APK, or validate notifications and shared behavior on physical devices.

Before submission, enable the Firebase services above, deploy rules/functions, seed appropriate rooms, and test two verified accounts: check in/out including a full room, join a group, exchange messages, accept a study session, and start/pause the same timer on both devices. Test a notification on a supported device. Confirm actual Firebase costs and billing before enabling paid services.

## Docs

* [Architecture and trust boundaries](docs/ARCHITECTURE.md)
* [Security notes](docs/SECURITY.md)
* [Planner evaluation (FOC-G1, FOC-G2)](docs/evaluation.md)
* [Final submission and presentation checklist](docs/SUBMISSION_AND_PRESENTATION.md)
* [Swamireddy's ownership notes](docs/OWNERSHIP_Swamireddy.md)
* [AI usage log](AI_Usage_Log.md)
