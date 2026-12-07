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
