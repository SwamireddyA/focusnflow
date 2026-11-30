# Swamireddy Ailuri: owned work and how to explain it

The rubric asks each member to trace an owned user action end to end, answer a live change question, and defend decisions. Study this file and the code it points to until you can do that without notes.

## What I own

| Feature | Code | Tests / evidence |
| --- | --- | --- |
| F1 auth + profile | `lib/features/auth/*` (incl. `auth_gate.dart`, wired into `lib/main.dart` `builder:`), `lib/features/profile/*`, `lib/core/validators.dart` | `test/unit_test.dart`, rules tests T1, T2 |
| F6 shared timer (Must-Solve C4) | `functions/timer_logic.py`, `functions/main.py:timer_action`, `lib/features/timer/*` | `functions/tests/test_timer_and_adapter.py`, `test/unit_test.dart`, rules test T10 |
| F7 Featured AI Logic | `functions/planner/heuristic.py`, `baseline.py`, `metrics.py`, `lib/features/planner/*` | `functions/tests/test_planner.py`, `docs/evaluation.md` |
| Master's feature + challenge | `functions/planner/optimizer.py`, `validation.py`, `eval/*` | `eval/results/*`, `docs/evaluation.md` |
| Security rules, schema, CI | `firestore.rules`, `storage.rules`, `firestore.indexes.json`, `.github/workflows/ci.yml` | `tests/rules/rules.test.mjs` |

## Trace 1: "Make my plan" (UG-03 / GR-03 style)

1. `PlanScreen._generate()` sets `_busy` (loading spinner) and calls `PlannerRepository.generate()`.
2. `generate()` calls the callable `generate_plan` with `weekStart`, `tzOffsetMinutes` and `mode` (from Remote Config `planner_mode`).
3. `main.py:generate_plan`:
   1. `_uid()` rejects signed-out or non-.edu users.
   2. It reads `users/{uid}`, `tasks` and accepted `studySessions`.
   3. `plan_adapter.build_problem()` converts dates into 30-minute slots.
   4. `planner.api.solve()` runs `validate()`, then the chosen planner. If CP-SAT fails, the heuristic runs instead.
4. The result is written to `users/{uid}/plans/{weekStart}` (deterministic id, so it is idempotent). The client cannot write there (rules: `allow write: if false`).
5. `planProvider` streams that document, and the screen shows blocks, stats, "At risk" chips and the unscheduled list.
6. **Failure path:** on network failure or timeout, `localDeadlineFirst()` runs on the phone and the screen shows "Basic plan".

## Trace 2: shared timer pause (Must-Solve C4)

1. The Pause button calls `TimerRepository.action('pause')` with a new `requestId` (uuid).
2. `timer_action` checks membership inside a Firestore transaction, then calls `timer_logic.apply_action(state, 'pause', server_now, ...)`.
3. A duplicate `requestId` returns the state unchanged. An invalid transition raises `TimerError`, which becomes FAILED_PRECONDITION and appears as a snackbar.
4. The new state is written to `timer/state`, and every member's `timerProvider` stream updates.
5. Each phone shows `remainingSeconds(serverNow)`. It never counts on its own, so a phone that was offline shows the right time as soon as it reconnects.

## Required questions: what to say and show

**FOC-G1:** "Evaluate personalized scheduling against a heuristic baseline on feasibility, deadline risk, workload balance, and missing or conflicting constraints."
- Show: the results table in `docs/evaluation.md`, then live, change a due date and press re-plan.
- Say: 200 synthetic students. Feasible plans: 10.5% deadline-first, 53.5% heuristic, 59.5% optimizer. Zero conflicts for both smart planners. Balance improved from 1.99 to 1.25 h std dev. Then state honestly that deadline-first has fewer at-risk tasks because it breaks the cap and the break rules.
- Constraint cases: C1-C4 (missing estimate, missing availability, cycle, conflicting deadlines). Run `pytest functions/tests -k "missing or cycle or conflicting"`.

**FOC-G2:** "Defend assumptions about difficulty and recovery as non-medical estimates, then demonstrate the optimizer's response to conflicting deadlines and recovery needs."
- Say: the 6 h cap, the break after 90 min of hard work and the hours-per-difficulty defaults are pacing heuristics we chose, not science. They are user-adjustable (Profile), labelled "suggestions", and we collect no health data.
- Show: case C5 (finals week, 3 hard tasks, 2 days). 13 h of work is needed but the cap allows 12 h. The optimizer reports 1 h unscheduled with 0 break violations. Deadline-first "fits" everything by scheduling an 8 h day and breaking 2 break rules.
- Limitation: the error-analysis example where the optimizer trades 30 minutes of deadline risk for balance, and the next experiment.

**Lifecycle GR-02:** compare the server-authoritative timer with local countdowns (`docs/ARCHITECTURE.md`, decisions table).

## Likely live change questions (practice each once)

| Asked to... | Change |
| --- | --- |
| Make the default daily cap 5 h | `functions/planner/models.py` `daily_cap_hours = 5.0`, then run pytest |
| Require a break after 60 min instead of 90 | `Settings.max_hard_run_minutes = 60` (or `plannerSettings.maxHardRunMinutes` in the profile doc) |
| Make deadline risk matter more | `optimizer.py` `W_RISK = 20`, then re-run `eval/run_eval.py` |
| Allow 4-hour timers | `timer_logic.py` `MAX_DURATION` and the slider max in `shared_timer_screen.dart` |
| Block non-GSU .edu emails | `Validators.campusEmail` and `isEdu()` in `firestore.rules` (`.*@(student[.])?gsu[.]edu$`) |

## Demo script (my part, about 8 minutes)

1. Sign up with a gmail address: rejected. Sign up with .edu: verification screen appears.
2. Onboarding: pick courses, mark evenings free, leave "show email" off.
3. Add 4 tasks: one with a blank estimate, and one with "must finish first".
4. Smart plan: show the blocks, stats and "At risk" chip. Switch to Basic plan and compare.
5. Turn on airplane mode and re-plan: the "Basic plan" banner appears (fallback).
6. Two phones in one group (open the group chat, then the timer icon): start the timer on A, pause on B, and show A pauses within about 2 s. Put A offline for 30 s, reconnect, and show the time is correct.
7. Firebase console: show that `plans/` and `timer/state` were written by the function, then show a rules test denying a client write (T10).
