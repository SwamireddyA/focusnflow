# AI Usage Log

## 2026-11-28 — Flutter foundation

- Codex read the FocusNFlow proposal and repository wireframes, then generated
  the initial Flutter project, navigation, demo screens, room/group state, and
  tests for Gowtham's proposed UI scope.
- Codex created the Firebase project and registered Android, iOS, and web apps
  using Gowtham's authenticated Firebase CLI. Firebase configuration was
  generated; Android initialization and a debug build were checked.
- The local demo state is not a substitute for Firestore, Cloud Functions,
  security rules, FCM, or the planner. These remain implementation tasks.
- The team should review the code, tests, Firebase ownership and project
  access, and explain the design and limits in the final demonstration.

## 2026-11-30 — Swamireddy: auth, planner, timer, rules, evaluation

Course policy: AI is an assistant; every use is logged, reviewed, and explainable by the member who owns the work.

| Date | Member | Tool | What was generated | What I verified / changed / rejected |
| --- | --- | --- | --- | --- |
| 2026-11-22 | Swamireddy Ailuri | Claude | First draft of the proposal and the wireframe images | Edited names and team details; checked every requirement against the course page |
| 2026-11-30 | Swamireddy Ailuri | Claude (Opus 5.5) | Initial implementation of my owned scope: planner (`functions/planner/*`), Cloud Functions (`main.py`, `timer_logic.py`, `plan_adapter.py`), security rules, rules tests, evaluation harness and synthetic data, Flutter auth/profile/planner/timer features, Dart unit tests, CI workflow, docs | See the verification entries below. **To do before the demo: read each file, run every test myself, and record changes I make here.** |

## Verification and rejected suggestions (2026-11-30)

1. **Rejected a wrong test.** The first prerequisite test asserted that the baseline had 0 prerequisite violations. Running pytest showed 1, which is correct (deadline-first ignores prerequisites). The assertion was fixed to expect 1.
2. **Caught a heuristic bug through testing.** The first heuristic placed a prerequisite so late that its dependent missed its deadline (the test failed with an empty slot list). The fix was to back-propagate deadlines: a prerequisite inherits "dependent's due minus the dependent's work".
3. **Changed after evaluation.** The first heuristic balanced days well but pushed work into the last 24 h. A "risk window" preference was added before the final evaluation run, and this tuning is reported in `docs/evaluation.md`.
4. **Kept an unfavourable result.** Deadline-first has fewer at-risk tasks than both smart planners. It is reported as a trade-off, not hidden.
5. **Not verified in the AI's environment:** the Flutter code was written without a Flutter SDK, and the rules tests without the Firestore emulator (both downloads were blocked there). They must pass `flutter analyze`, `flutter test` and `npm run test:rules` locally or in CI before they count as evidence.

## Licensing

OR-Tools (Apache 2.0), Firebase SDKs (Apache 2.0), Riverpod (MIT), uuid (MIT), intl (BSD). No copied third-party code.

## 2026-12-05 — Campus integration

- Gowtham used Codex to assist with the Firebase campus integration, tests, and documentation. The implementation and deployment should be reviewed and demonstrated by the team.

## 2026-12-05 — Implementation follow-up

- Gowtham used Codex to add password reset, room filtering, group membership controls, session overlap checks and revision, contact privacy, notification triggers, scheduled check-in expiry, private PDF storage, and initial Analytics and Crashlytics wiring.
- Codex ran local checks where available. Firebase deployment, concurrent transactions, notification delivery, crash reporting, Storage, and device behavior require independent verification; the team must review and explain the changes before presenting them.
- Codex added optional task-completion duration reporting and a course-level median for missing estimates. The owner should review the assumptions and evaluation limitations before the demo.
- Codex added five illustrative synthetic estimate scenarios and documented the unfavorable comparison against the difficulty default. These cases are not evidence of accuracy for real students.
- Codex added owner-confirmed server-side group deletion with a retryable marker and rules denying client activity during cleanup. Verify interrupted cleanup and concurrent requests against the emulator before relying on it.
