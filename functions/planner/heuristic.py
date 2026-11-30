"""Featured AI Logic: slack-aware sequencing heuristic.

1. Only tasks whose prerequisites are fully placed are "ready".
2. Among ready tasks, pick the one with the least slack
   (free capacity before its due date minus work still needed).
3. Place its slots one at a time, choosing the feasible slot on the
   least-loaded day (balances workload), preferring slots next to the
   task's other slots (fewer fragments), then earlier slots - while
   avoiding the 24 h risk window before the due date whenever possible.
A slot is feasible if it is free, before the due date, after all
prerequisite work, keeps the day under the cap and does not create a
hard-work run longer than the recovery limit.
"""
from __future__ import annotations

from typing import Dict, List

from .models import SLOTS_PER_DAY, Plan, Problem


def _hard_run_ok(assign: Dict[int, str], hard: set, s: int, limit: int) -> bool:
    run = 1
    i = s - 1
    while assign.get(i) in hard:
        run += 1
        i -= 1
    i = s + 1
    while assign.get(i) in hard:
        run += 1
        i += 1
    return run <= limit


def effective_deadlines(problem: Problem, free: List[int]) -> Dict[str, int]:
    """Pull each prerequisite's deadline earlier so its dependents still fit.

    If task D (needs n slots, effective due E) depends on P, then P must end
    before the slot where exactly n free slots remain before E.
    """
    eff = {t.id: t.due_slot for t in problem.tasks}
    dependents: Dict[str, List[str]] = {t.id: [] for t in problem.tasks}
    for t in problem.tasks:
        for p in t.prerequisites:
            dependents[p].append(t.id)
    by_id = {t.id: t for t in problem.tasks}
    for _ in range(len(problem.tasks)):          # relax until stable (DAG depth <= n)
        changed = False
        for p, deps in dependents.items():
            for d in deps:
                before = [s for s in free if s < eff[d]]
                need = by_id[d].needed_slots
                latest = before[-need] if len(before) >= need else 0
                if latest < eff[p]:
                    eff[p] = latest
                    changed = True
        if not changed:
            break
    return eff


def slack_heuristic(problem: Problem) -> Plan:
    st = problem.settings
    free: List[int] = problem.free_slots()
    eff_due = effective_deadlines(problem, free)
    hard = {t.id for t in problem.tasks if t.difficulty >= st.hard_difficulty}
    assign: Dict[int, str] = {}
    load = [0] * (problem.horizon_slots // SLOTS_PER_DAY + 1)
    done_at: Dict[str, int] = {}          # task id -> first slot after its last placed slot
    unscheduled: Dict[str, int] = {}
    remaining = {t.id: t for t in problem.tasks}

    while remaining:
        ready = [t for t in remaining.values()
                 if all(p in done_at or p in unscheduled for p in t.prerequisites)]
        if not ready:  # only possible with a cycle; validation reports it
            for t in remaining.values():
                unscheduled[t.id] = t.needed_slots
            break

        def slack(t):
            start = max([done_at.get(p, 0) for p in t.prerequisites] or [0])
            cap = sum(1 for s in free if start <= s < eff_due[t.id] and s not in assign)
            return cap - t.needed_slots

        task = min(ready, key=lambda t: (slack(t), eff_due[t.id], t.id))
        del remaining[task.id]
        if any(p in unscheduled for p in task.prerequisites):
            # a prerequisite did not fit, so this task cannot start: report it
            unscheduled[task.id] = task.needed_slots
            continue
        is_hard = task.id in hard
        earliest = max([done_at.get(p, 0) for p in task.prerequisites] or [0])
        need = task.needed_slots
        mine: set = set()
        bound = eff_due[task.id]
        while need:
            best = None
            for s in free:
                if s < earliest or s >= bound or s in assign:
                    continue
                d = s // SLOTS_PER_DAY
                if load[d] >= st.daily_cap_slots:
                    continue
                if is_hard and not _hard_run_ok(assign, hard, s, st.max_hard_run_slots):
                    continue
                adjacent = (s - 1 in mine) or (s + 1 in mine)
                in_risk = 1 if s >= task.due_slot - st.risk_window_slots else 0
                key = (in_risk, load[d], 0 if adjacent else 1, s)
                if best is None or key < best[0]:
                    best = (key, s)
            if best is None:
                if bound < task.due_slot:   # dependents will be late, but finish this task
                    bound = task.due_slot
                    continue
                break
            s = best[1]
            assign[s] = task.id
            mine.add(s)
            load[s // SLOTS_PER_DAY] += 1
            need -= 1
        if need:
            unscheduled[task.id] = need
        done_at[task.id] = (max(mine) + 1) if mine else earliest

    return Plan(mode="heuristic", assignment=assign, unscheduled=unscheduled)
