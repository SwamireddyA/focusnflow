# FocusNFlow: Campus Study Organizer

Flutter + Firebase app with live study-space availability, course study groups, a shared focus timer, and an AI study planner that turns deadlines and free time into a feasible, balanced plan.

**Team:** Swamireddy Ailuri (SwamireddyA) · Gowtham Revanur (Grevanur) · Graduate track
**Firebase project:** `focusnflow-gsu-gr-2026` · Android package `edu.gsu.focusnflow`
**Final deliverables:** Demo video: _link_ · Slide deck (.pptx): _link_ · APK: _GitHub Release link_

## Status

| Area | State | Owner |
| --- | --- | --- |
| App shell: 4 tabs (go_router), theme, Firebase init | Done | Gowtham |
| Sign-in (.edu only, email verification, Google), onboarding, profile (F1) | Done, Firebase-backed | Swamireddy |
| AI study planner + offline basic plan (F7), CP-SAT optimizer (Master's) | Done: Cloud Function + Plan tab | Swamireddy |
| Shared focus timer (F6, Must-Solve C4) | Done: Cloud Function + screen, opened from a group chat | Swamireddy |
| Security rules + emulator tests, CI | Done | Swamireddy |
| Rooms and occupancy (F2), groups (F3), chat (F4), sessions + FCM (F5) | UI done with **local demo data**; Firestore, Functions and rules wiring still to do | Gowtham |
| Analytics, Crashlytics, Remote Config console setup, APK | To do | Gowtham |

The Spaces and Groups screens still use in-memory demo data (labelled in the app). Don't demo them as live Firestore features until they're connected.

## Repository layout

| Path | What | Owner |
| --- | --- | --- |
| `lib/main.dart` | App shell, router, Spaces, Groups and Chat screens, demo campus state | Gowtham |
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
git checkout feature/swamireddy-core
flutter pub get
firebase login
firebase use default            # focusnflow-gsu-gr-2026 (from .firebaserc)
```

Firebase console (project owner):
1. **Authentication:** enable Email/Password and Google.
2. **Firestore** and **Storage:** create them in production mode.
3. **Remote Config:** add `planner_mode` = `optimizer`.
4. **Blaze plan:** Cloud Functions need it. A class demo stays inside the free usage.

```bash
firebase deploy --only firestore,storage   # rules + indexes
firebase deploy --only functions           # Python 3.12, us-east1
```

Seed data in the console:
- `courses/CSC6360` and `courses/CSC6520` with `{code: "CSC 6360"}`.
- For the timer demo, until groups move to Firestore, also add `courses/CSC6520/groups/algorithms` with `{name: "Algorithms study group", ownerId: <uid>, memberIds: [<uid of each phone>], maxSize: 6}`.

## Run and test

```bash
flutter run -d <android-device-id>
flutter analyze
flutter test                            # widget + unit tests
pytest -q functions/tests               # planner, timer, adapter: 28 tests
npm install && npm run test:rules       # security rules on the Firestore emulator
python eval/run_eval.py 3               # full 3-way planner evaluation (about 5 minutes)
flutter build apk --release             # APK for the GitHub Release
```

CI (`.github/workflows/ci.yml`) runs pytest, the rules tests and Flutter analyze/test on every push and pull request.

## Docs

* [Architecture and trust boundaries](docs/ARCHITECTURE.md)
* [Security notes](docs/SECURITY.md)
* [Planner evaluation (FOC-G1, FOC-G2)](docs/evaluation.md)
* [Swamireddy's ownership notes](docs/OWNERSHIP_Swamireddy.md)
* [AI usage log](AI_Usage_Log.md)
