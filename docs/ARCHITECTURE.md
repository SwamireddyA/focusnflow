# Architecture

```
 Flutter app (lib/)                         Firebase
 ------------------                         --------
 features/auth      --FirebaseAuth-------->  Authentication (.edu, verified email)
 features/profile   --Firestore r/w------->  users/{uid}, publicProfiles/{uid}
                    --callable------------>  delete_account, resumable cleanup
 features/planner   --Firestore r/w------->  users/{uid}/tasks
                    --callable------------>  generate_plan  (Python, us-east1)
                    <--Firestore stream----  users/{uid}/plans/{week}   (Function-written)
                    --Remote Config------->  planner_mode
 features/timer     --callable------------>  timer_action   (Python, transaction)
                    <--Firestore stream----  courses/{c}/groups/{g}/timer/state (Function-written)
 lib/main.dart      app shell + router (Gowtham); Spaces, Groups, Chat screens
                    (Firestore-backed campus screens and callable transactions)
```

## Layers

| Layer | Where | Rule |
| --- | --- | --- |
| Screens | `lib/features/*/..._screen.dart` | Show loading, success and failure; campus screens currently access Firebase directly |
| Repositories | `lib/features/*/..._repository.dart` | Auth, profile, planner and timer Firebase access is exposed with Riverpod providers |
| Pure logic | `lib/core/validators.dart`, `timer_state.dart`, `local_baseline.dart` | No Firebase imports; unit tested in `test/` |
| Server logic | `functions/main.py` | Auth + membership checks, transactions, writes with Admin SDK |
| Pure server logic | `functions/planner/*`, `timer_logic.py`, `plan_adapter.py` | No Firebase imports; pytest in `functions/tests` |

## Trust boundaries

| Data | Who writes | Why |
| --- | --- | --- |
| Profile, tasks, focus logs | Owner (validated by rules) | Private, low risk |
| Plans (AI output) | `generate_plan` only | Clients cannot fake AI results or metrics |
| Shared timer state | `timer_action` only | One authoritative clock; members cannot desync each other |
| Group membership, sessions, occupancy | Cloud Functions only | Capacity and session conflicts are checked in transactions; deployed concurrency remains unverified |
| Account deletion marker | `delete_account` only | Rules block a closing account while scheduled cleanup removes data and Auth identity |

## Key decisions and alternatives

| Decision | Alternative considered | Why this one |
| --- | --- | --- |
| Server-authoritative timer: store startedAt and paused totals; clients compute remaining time from server time | Each phone counts down locally and syncs events | Local counters drift and diverge after reconnects; the stored fields give every client the same answer, including after 30 s offline |
| requestId de-duplication in the timer transaction | Trust the client not to retry | Callables can be retried and taps doubled; a repeated delivery changes nothing (GR-03) |
| Plan stored at a deterministic id `plans/{weekStart}` | Append a new plan document per call | A retried or duplicate call overwrites the same document, so it is idempotent |
| Python Functions with OR-Tools CP-SAT | Hand-written search in Dart on the phone | A proven solver gives optimal or bounded answers in ~0.3 s; the same code runs in the evaluation harness |
| Offline fallback = deadline-first on the phone | Show nothing offline | The user always sees a plan, clearly labelled "Basic plan" |
| Email verification required in rules | .edu check only | An unverified .edu address could belong to someone else |

## Costs and latency (measured locally, not in production)

* Optimizer: median 100.55 ms and mean 116.78 ms in the latest 200-persona synthetic evaluation (3 s solver limit, 2 workers). Firebase invocation and cold starts are excluded. The configured server solver limit is 5 s, but production performance is unmeasured.
* Each plan reads the profile, its tasks and matching accepted sessions, and writes one plan. Actual cost depends on the number of matching documents and must be measured in the deployed project.
* Not yet measured: cold-start time of the Python function with OR-Tools (expected a few seconds; mitigated by the offline fallback and a 30 s client timeout).

## Notification recovery update — December 9

`functions/main.py` now scans surviving messages and study sessions from the last 24 hours (no earlier than 2026-12-09 00:00 UTC), with at most 200 newest records per event type per run. Trigger and reconciliation derive the same deterministic key from source path and event type; revisions also use their update timestamp. Queue creation is idempotent, and delivery rechecks current group membership and registered tokens. The scheduled worker runs every five minutes when deployed. Required collection-group indexes are in `firestore.indexes.json` but have **not** been deployed.

Recovery is bounded: deleted source documents, overwritten intermediate session revisions, records beyond the 24-hour window or outside the newest 200 per query, a scheduler outage, disabled or missing indexes, and persistent errors can still lose notifications. Recovery uses current membership; a new member could receive a delayed generic alert about an earlier event. Existing old event-ID queue markers are not compatible with the new keys, so a deployment over prior live traffic could re-notify already-notified records. The reconciliation floor is therefore settable per rollout through `FNF_RECONCILE_START`, clamped so it can never move earlier than the `v2:` scheme's start and falling back to the build-time default on an unusable value; the procedure, verification and rollback are in [DEPLOYMENT_CUTOVER.md](DEPLOYMENT_CUTOVER.md). Because Functions were never deployed, the replay window is currently empty. FCM delivery can still duplicate if a worker dies after FCM accepts a send. Exactly-once delivery is not guaranteed. No live Functions or FCM verification is claimed.

Local evidence: notification unit tests cover injected pre-queue interruption, duplicate recovery, bounded scans, partial send retry, removed-member filtering and unregistered-token cleanup; a Firestore emulator test injected the pre-queue interruption and verified one persistent pending marker after repeated recovery. Five Firestore transaction/recovery cases passed. Flutter analysis exited 0 with informational findings and 22 tests passed. The synthetic evaluation completed 720 runs; the previously reported unfavorable baseline and history-estimate findings remain. Firestore rules passed 20 and Storage rules passed 3. All **three** integrated local cases now pass on this working tree, reproduced on consecutive runs with `functions/venv` on Python 3.11.15 and Firestore on port 8084. An earlier run passed only two: account deletion returned ECONNRESET because the forked gunicorn worker that functions-framework starts aborts on macOS Objective-C fork safety (`+[NSMutableString initialize] may have been in progress in another thread when fork() was called`) during the Storage Admin SDK call in `purge_account`, after which gunicorn reports `Worker ... was sent SIGKILL`. The earlier attribution to Python 3.14 was **incorrect**: the crash reproduces identically with `functions/venv` on Python 3.11.15 and on 3.14.4, and the same Storage call succeeds in an ordinary non-forked process, so neither the deletion logic nor the bucket name is at fault. `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` only suppresses the abort message; the worker still dies. Serving through the non-forking Flask development server (`functions-framework --debug`) makes the case pass. `scripts/run_local_fullstack_macos.sh` applies both local workarounds inside the git-ignored `functions/venv` — the `python3.12` binary name the Firebase CLI requires for runtime discovery, and the non-forking server — and changes no product code. Linux CI has no Objective-C runtime and was never affected by this crash, but CI uses Python 3.12 and must still be checked on the exact commit. The official assignment host again failed DNS on December 9.
