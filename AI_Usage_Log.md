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
# 2026-12-06: Planner estimate boundary

OpenAI Codex reviewed slot allocation and changed fractional study estimates to round up to a complete half-hour slot, preventing plans from allocating less than the stated estimate. Added regression cases for fractional and exact estimates. A direct isolated check passed; the full planner suite and evaluation still need to run in an environment with the Python dependencies. The team must review and be able to explain this change.

# 2026-12-06: Common availability boundary

OpenAI Codex updated recurring common availability to carry windows after midnight into the following weekday, including Sunday to Monday, and to ignore malformed windows. Focused Python tests passed locally; the calculation still assumes all members share a local time zone and has not been verified against deployed Firebase or on devices. Team review is required.

# 2026-12-06: Input and room freshness validation

OpenAI Codex tightened timer duration validation to reject malformed values with a controlled error and adjusted the room capacity filter to use only fresh, valid reports. Added boundary tests. Live timer and room behavior still require deployed and multi-device testing; the team must review this work.

# 2026-12-06: Overdue tasks and prerequisites

OpenAI Codex changed the planner adapter to report overdue unfinished tasks, recognize completed prerequisites, and block planning when another prerequisite cannot be resolved. Added tests, including repeated planning on the same input; the Python suite passed locally. The warning and planner behavior still need end-to-end Firebase verification and team review.

# 2026-12-06: Group deletion unit checks

OpenAI Codex added tests for non-owner denial and interrupted group cleanup followed by an owner retry, using an in-memory Firestore substitute. These tests do not establish transaction isolation, concurrent deletion safety, or live Firebase behavior. The full Python suite passed locally; the team must review this work.

# 2026-12-06: Session state validation

OpenAI Codex added server-side checks that session responses and revisions apply only to valid, future, active sessions. Pure helper tests cover expired, cancelled, malformed and valid sessions. Live transaction and concurrency testing is still required; the team must review this work.

# 2026-12-06: Private study images

OpenAI Codex extended the private study file screen to upload and download JPEG and PNG images with progress, alongside PDFs. It added owner-only Storage rules and emulator test cases. Flutter analysis passed with informational findings. Emulator and real-device results must be recorded only after observation; Storage content type is client-supplied metadata and does not validate file bytes. Team review is required.

# 2026-12-06: Late-night availability and room suggestions

OpenAI Codex fixed common-availability handling for the onboarding grid's post-midnight windows and excluded future-dated or negative occupancy reports from suggested rooms. The Python suite passed locally; shared scheduling and room suggestions still need live service and device verification. Team review is required.

# 2026-12-06: Room preferences

OpenAI Codex added a session-only amenity preference to rank recently reported open rooms and a deterministic ranking test. This does not use private member profiles, does not persist the choice, and is not a group recommender. Flutter analysis passed; the new Flutter test and live room data still need verification. Team review is required.

# 2026-12-06: Course-prioritized group discovery

OpenAI Codex added a simple local ranking of enrolled courses by the student's nearest upcoming task, with a test case. It does not evaluate individual group fit or use other students' private data. The new code and test await execution and live verification; the team must review and explain its limits.

# 2026-12-06: Account cleanup, notifications, and campus map

OpenAI Codex added a server-owned account-deletion request with a durable marker, resumable cleanup, owner transfer and final Auth removal. It changed Firestore and Storage rules to block closing accounts, added related emulator/unit test cases, and linked the official GSU building map from the spaces screen. It also replaced one-shot notification markers with a queued send and scheduled retries for transient or partial FCM failures. Queue creation itself can still fail before persistence, and crashes after FCM accepts a send can duplicate delivery. The group ranking now uses local upcoming-task title overlap with public group names; that does not establish actual group compatibility or evaluation quality. New tests, Firebase deployment, service-agent permissions, interruption/concurrency behavior and device checks remain unverified until explicitly run and observed. The team must review this work.

OpenAI Codex subsequently added a task-based card linking to official GSU writing, tutoring, computer science guide and library pages. It uses the next unfinished task's title/course on device, with a generic fallback, and does not check appointments, resource quality or live availability. Team review and live verification are required.

# 2026-12-06 to 2026-12-07: Firebase setup and transaction evidence

OpenAI Codex, under Gowtham's instruction and approval of the irreversible `nam5` location, created the default Firestore database in production mode, enabled Email/Password and Google sign-in, registered the current Android debug-signing SHA fingerprints, downloaded the refreshed Android client configuration, and deployed Firestore rules and indexes to `focusnflow-gsu-gr-2026`. The two composite indexes reported READY. Gowtham declined a paid Blaze upgrade, so Functions and Storage were not deployed. The Firebase client configuration contains public app identifiers; no service-account credential was added.

Codex added three tests against the actual Firestore emulator for concurrent group joining, non-owner/owner deletion, and interrupted owner deletion with retry. An initial concurrent test surfaced an exhausted transaction retry as an unhandled `ValueError`; the callable wrapper now returns a retriable ABORTED error. On the revised working tree, Python reported 57 passed and 3 emulator-only skips, the emulator transaction tests 3 passed, Firestore rules 20 passed, and Storage rules 3 passed. Flutter analysis/test could not run in this restricted workspace because the installed Flutter SDK attempted to write its cache outside the writable project; CI must verify the exact pushed head. None of these tests proves live callable, FCM, Storage or device behavior. Codex also reconciled the evaluation text with the latest synthetic CSV, preserving the unfavorable deadline-risk and duration-estimate results. Both team members must review and explain these changes and their limits.

# 2026-12-07: Isolated free emulator demonstration

OpenAI Codex added an opt-in `FNF_USE_EMULATORS` Flutter build mode for local Auth, Firestore, Functions and Storage, with a visible banner and optional telemetry/token registration disabled. A first attempt to replace the Android default Firebase app was rejected by FlutterFire's default-app deletion guard; Codex instead routed the four demo services through a named app while leaving the default app untouched. It added a separate emulator configuration, a guarded disposable-account seeder, a two-case cross-service emulator test, CI coverage, and a reproducible guide. The local suite observed authenticated room/group/timer callables, two Firestore trigger queue records, and account cleanup; it did not send FCM, run scheduled jobs, or exercise the Flutter GUI. The seeder's test credentials were created in a mode-0600 temporary file and removed after verification. Flutter analysis exited successfully with 29 informational findings and 22 tests passed on this working tree. The local Functions emulator used Python 3.14 via a temporary 3.12-named shim; CI is configured to use actual Python 3.12 and must be observed after pushing. An Android build is being checked separately. The team must review the code and personally verify any demo behavior it presents.

The first full-stack CI run failed both cases because the Functions emulator tried to resolve application-default Google credentials on the uncredentialed runner. Codex restricted anonymous Admin SDK credentials to `demo-focusnflow` when both Auth and Firestore emulator hosts are present; production initialization still uses platform credentials. The two-case suite passed locally with application credentials intentionally unavailable. CI must verify this fix on the next pushed head.

GitHub Actions run 47731564132 passed all four jobs on `eef42f2`, including the full-stack emulator suite on Python 3.12. A first local APK attempt failed on a stale generated `BuildConfig 2.java` in `build/`; after `flutter clean` and offline dependency restoration, a new emulator-mode release APK built successfully and `apksigner verify` exited 0. The Android AVD failed to start in this workspace due a Qt NEON processor incompatibility, and `adb devices` showed none. No installation, authenticated walkthrough, live FCM, or live Functions/Storage result was claimed.

Codex extended the cross-service emulator checks with session conflict, revision/acceptance reset, the revision trigger, and owner-only group deletion with child cleanup. Three cases passed locally with ADC deliberately unavailable; CI and a real Android walkthrough remain to be observed. The team must review and explain these outcomes without implying push delivery.

All four CI jobs passed again on exact code head `66258fc` (run 47767475006). Codex inspected Firebase Remote Config through the console and CLI. The console's stale local draft reported version 0 and a version mismatch on attempted publication; Codex did not force an overwrite. The CLI then listed published version 1 and a version-specific export confirmed `planner_mode=optimizer`. This verifies publication, not an in-app fetch or live toggle. The Analytics dashboard showed an enable flow; its linked-account setup requires accepting Google Analytics terms, so Codex left it disabled for the owner. No Analytics or Crashlytics console events were claimed.

Codex checked Android's cleartext policy against Firebase's emulator documentation and added a network security exception scoped to the Android emulator host alias `10.0.2.2`; the base policy denies other cleartext traffic. This is required for HTTP callable emulation on current Android targets. It still needs installation and an actual request from the APK to verify the device behavior. The owner should review this local-network allowance before any store release.

After the owner authorized the Crashlytics Gradle upload, the release-mode emulator-demo APK built and its signature and packaged network configuration were inspected. No app workflow was inferred from that build. A separate automatic approval review rejected restarting the Firebase emulators when the CLI contacted cloud metadata infrastructure with possible instance credentials. Codex did not work around the rejection. The previously installed Android app was not uninstalled after its signing certificate conflicted with the demo APK, preserving its local data. The authenticated Android walkthrough and live Firebase services remain open.

Codex compared the certificate of the installed emulator app with the owner's existing local Android debug keystore without printing or copying the private key. A copy of the demo APK was signed offline with that same key, verified, and installed as an update. An observed emulator screen displayed the sign-in form and orange emulator banner. This does not verify authenticated workflows, server responses, notifications or live Firebase. The compatible APK remains local and should not be presented as a tested final release.
# 2026-12-07: Integrated emulator follow-up and build evidence

OpenAI Codex reviewed the official graduate rubric and found the prior Android demo had authenticated onboarding, task and group creation, but the split local emulator setup returned a room transaction error and could not read group messages or sessions. A task produced a local deadline-first fallback, not proof of the server optimizer. Codex added a configurable Firestore port for emulator builds and documented the alternate-port setup. A fresh isolated Auth/Firestore/Functions/Storage suite passed three cross-service tests on Firestore port 8081; Flutter analysis exited 0 with 29 informational lints and all 22 Flutter tests passed. The Android rebuild was blocked or stalled by sandboxed SDK/Gradle cache access, so the fresh suite has no verified device result yet. Codex added a CI job to build a short-lived demo APK artifact; its result and installation must be checked after pushing. This is emulator-only, synthetic evidence; the team must review and explain the work.

On December 8, the first CI APK job failed because its Flutter version required Android Gradle Plugin 9.1.1 while the project pinned 9.1.0. A separate remote commit made exactly that version change; Codex verified its tree matched the same local fix and synchronized the local branch without overwriting remote work. All five CI jobs then passed on `e2406dd` (run `47882909067`). Codex verified the CI APK signature and package, made a local copy signed with the emulator's existing debug certificate, installed it without deleting app data, and observed process launch with the prior demo task. No new authenticated workflow or server optimizer behavior was inferred from installation. The artifact remains debug-signed and short-lived; the team must review and provide a tested, accessible final artifact.

# 2026-12-08: Integrated Android walkthrough and callable compatibility

OpenAI Codex used the local Android emulator, Firebase Local Emulator Suite, GitHub Actions and repository tests to check the app's actual workflow after the first split-service attempt. The `a6e0c57` port-8082 APK, installed after re-signing a local copy to preserve emulator app data, signed into disposable verified emulator-only accounts. In the Android UI it created a task and group, checked into an illustrative room, sent and soft-deleted a group message, proposed and accepted a study session using two accounts, started and paused a shared timer across app relaunch and account switch, and displayed common availability after adding a shared block. The first planner callable failed because Flutter encoded the time-zone integer as a protobuf Int64Value object; Codex fixed the Python parsing and timer-duration parsing, added a full-stack protocol test and malformed-value unit cases, and observed a generated plan in the same UI after hot reload. The generated plan left work unscheduled with only a past Monday block. A room freshness label initially stayed Unknown after check-in, so Codex allowed a two-minute future clock skew and periodic UI refresh; this last UI change is CI-tested but still needs a final APK check. Rapid automated taps and a local-service interruption briefly produced a blank screen; relaunch restored it, without establishing the cause. All five CI jobs passed on `519d57e` (run `47944015323`); Python locally passed 58 tests with three emulator-only skips and the combined three-case full-stack suite passed. No live Functions, Storage, FCM, Analytics or two-device claim follows from the local demo. Both team members should review the implementation and limits before presenting it.

The same disposable account added future availability and re-ran the planner on Android; its task was then scheduled with zero unscheduled work. Privacy-safe screenshots capture this feasible case, room freshness, an accepted group session and a deleted-message placeholder, and shared availability. A long demo group title wrapped badly beside the action icons, so Codex moved those controls to a separate row in `02f69d0`. These screenshots and emulator-only cases must not be presented as live Firebase or simultaneous-device evidence.

All five CI jobs passed for `02f69d0` (run `47983449827`). Codex verified the raw APK signature, updated the running Android emulator with an offline copy signed using its existing debug certificate, and observed the corrected group header and the same authenticated planner, room and group screens. It created and owner-deleted a separate disposable group through the UI; the group disappeared from the list. The CI-signed raw APK was published as a clearly labeled emulator-only prerelease tied to `02f69d0`, with the local port setup and certificate limitation disclosed. The signed-out asset download and clean-AVD installation have not been completed, and the project remains a draft PR pending the live-service and presentation requirements.

Codex added an alternate CI Android demo build using Firestore port 8083 after prior local emulator processes occupied ports 8080–8082. All five CI jobs passed on `b9a579a`. It installed an offline re-signed copy of that APK without clearing existing Android data and used a fresh integrated local suite. A disposable account uploaded and downloaded a public demo PNG through the app; hashes matched, and a second account's direct Storage read was denied. A message sent while the emulator was disconnected remained visible after a force stop and appeared once in the local server after reconnection; the server had zero matching messages while disconnected. This is one local device and a simulated Firebase environment. The team must review the evidence and repeat any claimed live or simultaneous-device scenario itself.

Codex assembled a presentation handoff and acceptance matrix from the committed screenshots, reproducible CSV results, exact CI head and read-only Firebase console observations. It verified that the publicly linked debug-signed emulator APK downloaded without GitHub authentication and matched the published hash, while a second AVD could not launch from this shell. The official assignment site did not resolve during this final check, so the previously reviewed rubric transcription remains the checklist; no new official-page claim was invented. It did not enable billing, Analytics, or live Functions/Storage, and did not claim a clean install, real campus login, two-device sync or live notification/crash evidence. Both team members must review and explain their own work before recording.

On December 8 Codex restarted the isolated four-service Firebase demo suite, seeded new disposable accounts, and used two Android emulators with the port-8084 CI APK. It observed a group join, one cross-device message, timer start and remote pause, a session revision and sequential check-ins filling an illustrative room. A concurrent occupancy attempt was invalid because one device was outside the app; no race result or timing measurement is claimed. The public 8082 APK had previously been clean-installed to a disposable AVD and opened to sign-in; its authenticated walkthrough remains unverified. Five CI jobs passed on `27cc8f6` before this evidence update. The official course site again failed DNS. Team review, remaining acceptance and live-service checks are required.

On December 8 Codex independently downloaded and verified the public demo APK hash and v2 signature, clean-installed it on disposable emulator-5556 and observed its sign-in screen. It added and ran an isolated Firestore emulator test for two competing check-ins for one room seat; four transaction tests passed, including competing group join and interrupted deletion retry. It updated the evidence handoff and assigned the requested presenter questions subject to each person’s review. No live Firebase or measured drift claim follows.

On December 9 Codex added bounded source-document reconciliation for pre-queue notification failures, deterministic queue keys and collection-group index configuration. It added mock and real Firestore-emulator tests for interruption/recovery, duplicates, partial failure, stale tokens and changed membership. Five Firestore transaction/recovery tests, 20 Firestore rules tests, three Storage rules tests, 22 Flutter tests and the 720-run synthetic evaluation passed locally; the Python suite passed 63 tests with five emulator-only cases skipped outside the emulator. The integrated local account-deletion request failed with ECONNRESET after the local Python 3.14 worker crashed; no success is claimed for that case. Console access was unavailable, and a read-only CLI returned two existing Firestore composite indexes but showed Remote Config template version 1 without verifying an in-app fetch. The official course host failed DNS. The team must review the code, recovery limits and deployment cutover; no live push or exactly-once guarantee was verified.

# 2026-12-09: Root-cause diagnosis of the integrated account-deletion failure

Claude (Anthropic, run through Claude Code) was asked to continue from `docs/evidence/HANDOFF.md`. It investigated the one item the handoff recorded as **not verified**: the integrated full-stack account-deletion case that returned `ECONNRESET`, which the handoff attributed to the local Python 3.14 Functions worker.

That attribution was wrong, and Claude corrected it with reproduction rather than argument. The pure Python suite passes identically on Python 3.11.15 and 3.14.4 (63 passed, 5 emulator-only skips on each), and the full-stack failure also reproduces identically on both versions, so the Python minor version is not the cause. Reading the Functions emulator's debug log showed the actual failure: the forked gunicorn worker that functions-framework starts aborts on macOS Objective-C fork safety (`+[NSMutableString initialize] may have been in progress in another thread when fork() was called`) during the Storage Admin SDK call in `purge_account`, after which gunicorn reports `Worker ... was sent SIGKILL`. Claude confirmed the Storage call itself is sound by running the same `list_blobs` request in an ordinary non-forked process against the Storage emulator, where it succeeds for both the hardcoded production bucket name and the emulator's own bucket. It also confirmed that `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` only suppresses the abort message while the worker still dies. Serving through the non-forking Flask development server makes the case pass: three of three cases, repeated on consecutive runs and after a from-scratch virtualenv rebuild.

Claude briefly changed `functions/account_deletion.py` to make the bucket name configurable while testing a competing hypothesis, then **reverted it** once the probe showed the bucket name was irrelevant to the crash. No product code is modified by this work.

Claude also found a second, separate obstacle: the Firebase CLI resolves the Python runtime by invoking `python3.12` inside `functions/venv` because the config declares `"runtime": "python312"`, so a virtualenv built from a different minor version loads **zero** function definitions. The earlier sessions' `python3.12` shim pointed at Python 3.14, which is how the crashing runtime was selected in the first place.

Both obstacles are now encoded in `scripts/run_local_fullstack_macos.sh`, which documents each one, applies both workarounds inside the git-ignored `functions/venv`, and prefers the untracked port-8084 emulator config because stale emulators from earlier sessions still hold ports 8080–8083 on this machine. Claude left those four orphaned Firestore emulators running at the owner's instruction and stopped only the suite started that morning, whose worker it needed to replace.

Environment note for reproducibility: this host has no Python 3.12, so the virtualenv was built with Homebrew Python 3.11.15; CI remains the only Python 3.12 evidence. Java came from Android Studio's bundled JDK 25. The emulators and the repository checkout used for this work live at `~/Documents/ChatGPT/MAD Project/focusnflow`.

Limits. This is local emulator evidence on one macOS host. It does not deploy or verify live Functions, Storage, FCM delivery, Analytics or Crashlytics, does not establish exactly-once notification delivery, does not measure timer drift, and does not re-run CI on the exact head; the final-head CI result must still be recorded. The team must review the diagnosis and explain it in their own words before presenting it.

# 2026-12-09: Notification deployment cutover control

Claude (Anthropic, run through Claude Code) addressed the open reliability item that the evidence docs recorded as needing "a migration/cutover plan to prevent replay". Reading `functions/main.py` showed the hazard precisely: queue markers were previously keyed on the raw Firestore trigger event id and are now keyed on a deterministic `v2:{kind}:{path}:{version}` key. The two key spaces never collide, so a deployment over prior live traffic would find no marker for records the old code had already notified and would queue them again. With the floor hardcoded in the past, the exposure was up to 24 hours of already-notified records, capped at 200 per event type per run.

Rather than only describing the risk, Claude made the floor settable per rollout. `_reconcile_start()` reads `FNF_RECONCILE_START` (RFC 3339, UTC), falls back to the build-time default when the value is absent, unparsable or missing a UTC offset so that a bad value cannot silently disable the guard, and clamps the result with `max()` so the floor can never move earlier than the `v2:` scheme's start, which would reintroduce the replay it prevents. Four unit tests cover the default, the environment override, the clamp and rejection of unusable input. `docs/DEPLOYMENT_CUTOVER.md` records the procedure, the index prerequisite, verification, rollback and the recovery limits this does not change, and the five evidence documents now link to it instead of describing the plan as missing.

Verified locally: Python 68 passed with 5 emulator-only skips (up from 63 passed), five Firestore transaction/recovery cases, three full-stack cases, 20 Firestore rules, three Storage rules, 22 Flutter tests, and `flutter analyze` exit 0. One Firestore-emulator transaction run failed once and did not reproduce across four later runs; its failing case was not captured at the time. An independent audit then reproduced it and named it `test_concurrent_join_never_exceeds_capacity`, and it is diagnosed and fixed in the following entry.

Limits. The replay window is empty today only because Functions were never deployed; the project remains on Spark and the owner declined Blaze. The required collection-group indexes in `firestore.indexes.json` are still not deployed, and reconciliation fails without them. This change does not establish live Functions, live FCM delivery, or exactly-once semantics, and no cutover has actually been performed. Gowtham owns GR-03 and must review and explain this control himself.

# 2026-12-09: Concurrent-join test flake diagnosed as a test defect

An independent audit by another model reproduced the intermittent Firestore-emulator failure that the previous entry could not name. It is `test_concurrent_join_never_exceeds_capacity`, failing roughly once in ten full-file runs with zero successful joins instead of one, and the audit noted the test discarded both `HttpsError` values so the cause stayed hidden.

Claude (Anthropic, run through Claude Code) found the cause in the server contract rather than in the transaction. `main._run_transaction` exists specifically to convert an exhausted Firestore retry into `Err.ABORTED` ("Concurrent change. Please try again."), which is a documented, intended outcome under contention. When two callers race a `Barrier` for the single remaining seat, both can occasionally exhaust their retries, so both are refused and no one joins. Capacity is never exceeded, which is the property the test's own name claims. The failing assertion, `sum(...) == 1`, demanded that contention never exhausts retries, which the server never promised. **This was a defect in the test, not in the product**, and no capacity or authorization behaviour needed changing.

Measurement supports that reading. A 100-round instrumented replay of the race on the Firestore emulator produced one winner and two seats in every round, with the capacity invariant holding every time; refusals were 99 `failed-precondition` (the loser meeting a full group) and 1 `aborted`, confirming the abort path is real and reachable rather than theoretical.

The rewritten test is stricter, not looser. It records each refusal code and tolerates only `ABORTED` and `FAILED_PRECONDITION`, so a permission, not-found or internal regression now fails immediately and is named, where the old test reported only `assert 0 == 1`. After every round it asserts at most one winner and that the seat count equals exactly one plus the accepted joins, which catches both an over-capacity write and a write with no winner. It retries the race up to six rounds so a tolerated double abort no longer fails the run, and still requires that a join eventually succeeds, so the test cannot pass vacuously.

Claude verified this by mutation testing rather than by repetition alone. Disabling the capacity guard failed the test with "two callers took the same single seat"; forcing the enrolment check to deny failed it with the two `PERMISSION_DENIED` codes named; forcing every transaction to abort failed it with "no caller ever joined; 6 rounds all aborted", proving the retry loop is bounded and reachable and that persistent aborts are still caught. `functions/main.py` was restored byte-identical after each mutation, and only the test file changed.

Verified after the change: 25 consecutive full-file transaction runs passed, then 5 passed again on a freshly started emulator; Python 68 passed with 5 emulator-only skips; three full-stack cases; 20 Firestore rules; 3 Storage rules; 22 Flutter tests; `flutter analyze` exit 0 with 30 informational findings locally on Flutter 3.47.2, against 44 reported by CI's newer Flutter — a toolchain difference, not a code change.

Limits. The audit could not complete the full-stack, Storage rules or Flutter runs in its own restricted environment, so those numbers are Claude's local results on this host and CI's, not the audit's independent confirmation. A rewritten test that now tolerates a double abort cannot prove the abort rate is low in production; the measured rate is emulator-only. Nothing here establishes live Functions, live FCM delivery or deployed behaviour. Gowtham owns GR-03 and should be able to explain why the tolerated abort is correct rather than a weakened assertion.
