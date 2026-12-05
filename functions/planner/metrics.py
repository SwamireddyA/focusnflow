"""One evaluator shared by all planners, so comparisons are fair.

Metrics (named in the proposal's Featured AI Logic contract):
  conflicts        violations of hard rules (must be 0)
  unscheduled_h    hours of work that did not fit
  balance_std_h    std dev of daily study hours (lower = more even)
  deadline_risk    tasks unfinished or finishing within the risk window
  feasible         every task fully placed and zero conflicts
"""
from __future__ import annotations

import statistics
from typing import Dict

from .models import SLOTS_PER_DAY, SLOTS_PER_HOUR, Plan, Problem


def evaluate(problem: Problem, plan: Plan) -> Dict[str, float]:
    st = problem.settings
    free = set(problem.free_slots())
    by_id = {t.id: t for t in problem.tasks}

    availability_v = sum(1 for s in plan.assignment if s not in free)
    after_due_v = sum(1 for s, tid in plan.assignment.items() if s >= by_id[tid].due_slot)

    prereq_v = 0
    for t in problem.tasks:
        mine = plan.slots_of(t.id)
        if not mine:
            continue
        for p in t.prerequisites:
            theirs = plan.slots_of(p)
            if (theirs and max(theirs) >= min(mine)) or plan.unscheduled.get(p, 0) > 0:
                prereq_v += 1

    days = problem.horizon_slots // SLOTS_PER_DAY
    load = [0] * days
    for s in plan.assignment:
        load[s // SLOTS_PER_DAY] += 1
    cap_v = sum(1 for l in load if l > st.daily_cap_slots)

    hard = {t.id for t in problem.tasks if t.difficulty >= st.hard_difficulty}
    recovery_v, run = 0, 0
    for s in range(problem.horizon_slots + 1):
        if plan.assignment.get(s) in hard:
            run += 1
        else:
            if run > st.max_hard_run_slots:
                recovery_v += 1
            run = 0

    avail_days = sorted({s // SLOTS_PER_DAY for s in free})
    daily_h = [load[d] / SLOTS_PER_HOUR for d in avail_days] or [0.0]

    risk = 0
    for t in problem.tasks:
        mine = plan.slots_of(t.id)
        if plan.unscheduled.get(t.id, 0) > 0 or not mine or max(mine) >= t.due_slot - st.risk_window_slots:
            risk += 1

    conflicts = availability_v + after_due_v + prereq_v + cap_v + recovery_v
    unscheduled_h = sum(plan.unscheduled.values()) / SLOTS_PER_HOUR
    return {
        "conflicts": conflicts,
        "prereq_violations": prereq_v,
        "cap_violations": cap_v,
        "recovery_violations": recovery_v,
        "unscheduled_h": round(unscheduled_h, 2),
        "unscheduled_tasks": sum(1 for v in plan.unscheduled.values() if v > 0),
        "balance_std_h": round(statistics.pstdev(daily_h), 3),
        "max_day_h": round(max(daily_h), 2),
        "deadline_risk": risk,
        "feasible": int(conflicts == 0 and unscheduled_h == 0),
    }
