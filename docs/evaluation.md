# Planner evaluation (FOC-U2 / FOC-G1 / FOC-G2)

Owner: Swamireddy Ailuri · Reproduce: `python eval/generate.py && python eval/run_eval.py 3`
Raw results: `eval/results/summary.csv`, `per_scenario.csv`, `by_archetype.csv`, `edge_cases.csv`

## Latest rerun — 2026-12-06

The current CSVs were regenerated with Python 3.14 using `/tmp/focusnflow-venv/bin/python eval/run_eval.py 3` (720 planner runs). For the 200 normal synthetic personas, feasibility was 10.5% / 53.5% / 59.5% for baseline / heuristic / optimizer. Mean unscheduled hours were 3.272 / 3.963 / 3.647; mean deadline-risk tasks were 1.895 / 2.305 / 2.070. The baseline had 3.14 conflicts per persona, versus zero for both constrained planners. Mean workload standard deviation was 1.991 / 1.272 / 1.253 hours. These figures do not establish real-student performance. The baseline placed more work and had lower deadline risk while violating the modeled constraints. The optimizer's median measured run time was 101 ms in this environment, with no optimizer fallbacks in normal scenarios. In 40 half-availability scenarios, mean deadline-risk counts were 4.05 / 4.70 / 4.275, respectively. Runtime and some solver outcomes vary by machine and solver version.

The new group suggestion sorts enrolled-course groups locally by whether a public group name shares a distinctive word with the student's upcoming private task title and whether the group has space. A deterministic test covers a match, a generic name, a full group and the wrong course. The resource card selects an official GSU page from the next unfinished task's course or writing-related title, with a general library fallback; a test covers these branches. There is no ground-truth group-fit or resource-use dataset, no measured precision or recall, and no claim that these rules improve outcomes over alphabetical or generic links. Room amenity suggestions are likewise an unvalidated user preference.

The tables below are aligned with the committed CSVs. The synthetic harness exercises planner inputs directly: it does not measure the Firestore adapter's session boundaries, overdue warnings, or history-estimate accuracy.

## Setup

| Item | Value |
| --- | --- |
| Data | Synthetic only: 5 seeds x 40 personas = 200 students, 14-day horizon, 30-min slots. 8 archetypes x 5 each: steady, heavy, finals cluster, part-time worker, night owl, prerequisite chains, noisy (40% blank) estimates, sparse availability. 0-3 accepted 2-hour group sessions per student are blocked out. |
| Planners | **Baseline**: deadline-first sort, earliest free slots (non-AI). **Heuristic** (Featured AI Logic): slack-aware sequencing with prerequisites, back-propagated deadlines, daily cap, recovery breaks and load balancing. **Optimizer** (Master's): CP-SAT constrained optimization, 3 s limit in the evaluation (5 s in the app), 2 workers. |
| Scoring | One shared evaluator (`functions/planner/metrics.py`) for all planners. |
| Metrics | **Feasible** = all work placed and 0 conflicts. **Conflicts** = prerequisite order, after-due, over-cap or recovery violations. **Unscheduled h** = work that did not fit. **Balance** = std dev of daily study hours on days with free time. **Deadline risk** = tasks unfinished or finishing within 24 h of the due date. |
| Spread | Mean of the 5 per-seed means, ± the std dev across seeds. |

## Results (200 students, normal availability)

| Planner | Feasible | Conflicts / student | Unscheduled h | Balance (std h) | Peak day h | Deadline-risk tasks | Time (mean) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline (deadline-first) | 10.5% ± 3.3 | 3.14 | **3.27** | 1.99 ± 0.04 | 5.11 | **1.90** ± 0.16 | 0.005 ms mean |
| Heuristic (Featured AI) | 53.5% ± 4.6 | **0** | 3.96 | 1.27 ± 0.02 | 4.08 | 2.31 ± 0.14 | 0.66 ms mean |
| Optimizer (CP-SAT) | **59.5%** ± 4.8 | **0** | 3.65 | **1.25** ± 0.04 | **3.88** | 2.07 ± 0.20 | 116.78 ms mean |

Pairwise, the optimizer was feasible for 12 personas where the heuristic was not, and never the reverse. The optimizer's median recorded run time in `per_scenario.csv` was 100.55 ms. No optimizer fallback was recorded in the 200 normal scenarios. These machine-dependent timings exclude Firebase invocation and cold starts.

## What the results do and do not support

1. **Supported:** both smart planners produce zero rule violations, against 3.1 per student for deadline-first, and spread daily work about 37% more evenly (1.25-1.27 h vs 1.99 h std dev; peak day 3.9 h vs 5.1 h).
2. **Supported:** the optimizer beats the heuristic on feasibility (+6 percentage points) and fits about 0.32 h more work per student, at a measured mean of 117 ms per synthetic plan in this run.
3. **Not supported:** "fewer deadline risks than deadline-first." Deadline-first has the fewest at-risk tasks (1.90) and the least unscheduled work (3.27 h), because it ignores the 6 h daily cap and the recovery breaks. Respecting those limits costs capacity. This is the central trade-off (FOC-G2).
4. **Caveat about our own metric:** most baseline conflicts are violations of a recovery-break rule we defined. The conflict count reflects our pacing assumptions, not proven harm; the CSV does not break down all normal-scenario conflict types, so the older 604/628 attribution is not claimed for this rerun.

## Stress test: availability halved (seed 1, 40 students)

| Planner | Feasible | Unscheduled h | Deadline risk |
| --- | --- | --- | --- |
| Baseline | 5.0% | 10.56 | 4.05 |
| Heuristic | 12.5% | 10.94 | 4.70 |
| Optimizer | 12.5% | 10.76 | 4.28 |

With half the free time no planner can fit the work; the planners differ mainly in reporting it honestly as unscheduled rather than breaking rules.

## By archetype (feasible rate, 25 students each)

| Archetype | Baseline | Heuristic | Optimizer |
| --- | --- | --- | --- |
| Steady | 12% | 88% | 88% |
| Finals cluster | 12% | 96% | 96% |
| Noisy / blank estimates | 12% | 84% | 88% |
| Prerequisite chains | 20% | 60% | **84%** |
| Night owl | 16% | 60% | 68% |
| Heavy load | 0% | 12% | 24% |
| Sparse availability | 8% | 20% | 20% |
| Part-time worker | 4% | 8% | 8% |

Poorly represented case: **part-time workers and sparse availability** (8-20% feasible for every planner). Their workload exceeds their free time. A planner cannot fix that; the useful output is an early, specific list of what will not fit.

## Error analysis: where the optimizer does worse

Across the 200 normal personas, the optimizer had more at-risk tasks than the heuristic for **40** and fewer for **66**, as counted from `per_scenario.csv`. The `finals_cluster` archetype averages **0.72** deadline-risk tasks for the optimizer versus **0.16** for the heuristic, even though the optimizer has slightly better workload balance (1.264 versus 1.335 h standard deviation). This is an unfavorable result: the objective can trade deadline margin for an even load. **Next experiment:** make "no work in the risk window" a hard constraint when feasible, or increase its weight, then rerun the same seeds. No improvement is claimed without that rerun.

## Edge and constraint cases (`eval/edge_cases.py`)

| Case | Result (heuristic / optimizer) |
| --- | --- |
| E1 five tasks due the same night | All placed, 0 conflicts; optimizer has 1 deadline-risk task while the heuristic has 0 |
| E2 zero free time before deadline | 2 h reported unscheduled, no crash |
| E3 task added the night before | Placed in the 3 h window |
| E4 prerequisite chain of 4 | Correct order; baseline breaks order twice |
| E5 more work than availability | 3 h unscheduled; baseline also breaks 2 recovery rules |
| C1 missing estimate | MISSING_ESTIMATE warning, 5 h difficulty default used |
| C2 missing availability | NO_AVAILABILITY error, planning blocked with a prompt |
| C3 prerequisite cycle | PREREQ_CYCLE error naming the loop, planning blocked |
| C4 prerequisite due after dependent | CONFLICTING_DEADLINES warning; prerequisite pulled earlier, order kept |
| C5 finals week, 3 hard tasks, 2 days (G2 demo) | 13 h needed, 12 h allowed by the 6 h cap: 1 h unscheduled, 0 recovery violations. Baseline places everything by scheduling an 8 h day (over the cap) and breaking 2 recovery rules |

## Assumptions (non-medical)

Daily cap 6 h, a break after 90 minutes of difficulty 4-5 work, a 24 h risk window, and default hours by difficulty (1, 2, 3, 5, 8 h) are **productivity heuristics we chose**. They are not validated cognitive-load or health findings. They are configurable per user (Profile) and per deployment (Remote Config), labelled "suggestions" in the app, and no health or grade data is collected.

## Limitations

* All data are synthetic; there is no real-student validation yet.
* The evaluator measures the plan, not whether students follow it.
* The evaluation exercises the planner model directly. It does not validate the current Firestore adapter, timezone transitions, user interface, or live session conflicts. The offline fallback does not check group sessions, prerequisites or recovery limits and must not be represented as conflict-free.
* The scheduler runs use synthetic task estimates rather than evaluating the optional course-history estimate end to end. The app can use a median of at least three explicitly reported completed-task durations for missing estimates in the same course. A separate five-case synthetic check (`python3 eval/history_estimates.py`) gives mean absolute errors of 1.40 hours for history and 0.80 hours for the difficulty-3 default. The history heuristic is worse on this illustrative set: one case predicts 1 hour for a 4-hour task. This does not establish real-student accuracy or show how estimate errors affect the optimizer; more data and evaluation are needed.

On December 9 a separate temporary copy completed the full 720-run evaluation. Normal feasibility remained 10.5% baseline, 53.5% heuristic and 59.5% optimizer; mean unscheduled hours 3.272 / 3.963 / 3.647 and deadline-risk counts 1.895 / 2.305 / 2.070 respectively. Results are synthetic; timing varies by environment. The checked-in CSVs were not replaced.
