"""Master's Level Challenge: study scheduling as constrained optimization.

Decision variable  x[t,s] = 1 if task t is studied in 30-min slot s.

Hard constraints
  * only free slots, at most one task per slot
  * slots before the task's due date
  * prerequisites: every slot of a prerequisite ends before any slot of the
    dependent task starts
  * daily cap: at most `daily_cap_slots` study slots per day
  * recovery: in any window of (max_hard_run + 1) consecutive slots, at most
    max_hard_run slots of hard (difficulty >= 4) work -> forces a break

Objective (weighted, lower is better)
  1000 * unscheduled slots      (place all work if at all possible)
  +  5 * slots inside the 24 h risk window before a due date
  +  2 * |daily load - average daily load|  (workload balance)
  +  5 * max daily load

The cap, break rule and weights are productivity assumptions, not
validated cognitive-load or medical findings (see docs/evaluation.md).
Solved with OR-Tools CP-SAT under a time limit; if no solution is found the
caller falls back to the heuristic.
"""
from __future__ import annotations

import time
from typing import Dict, List, Tuple

from ortools.sat.python import cp_model

from .models import SLOTS_PER_DAY, Plan, Problem

W_UNSCHEDULED = 1000
W_RISK = 5
W_BALANCE = 2
W_PEAK = 5


def cp_sat(problem: Problem, time_limit_s: float = 5.0, workers: int = 2, seed: int = 0) -> Plan:
    st = problem.settings
    free: List[int] = problem.free_slots()
    free_set = set(free)
    days = problem.horizon_slots // SLOTS_PER_DAY
    hard = {t.id for t in problem.tasks if t.difficulty >= st.hard_difficulty}
    m = cp_model.CpModel()

    x: Dict[Tuple[str, int], cp_model.IntVar] = {}
    for t in problem.tasks:
        for s in free:
            if s < t.due_slot:
                x[t.id, s] = m.NewBoolVar(f"x_{t.id}_{s}")

    # one task per slot
    for s in free:
        vs = [x[t.id, s] for t in problem.tasks if (t.id, s) in x]
        if len(vs) > 1:
            m.AddAtMostOne(vs)

    # coverage with slack variable for unplaceable work
    u = {}
    for t in problem.tasks:
        vs = [x[t.id, s] for s in free if (t.id, s) in x]
        u[t.id] = m.NewIntVar(0, t.needed_slots, f"u_{t.id}")
        m.Add(sum(vs) + u[t.id] == t.needed_slots)

    # prerequisites via start/end markers
    H = problem.horizon_slots
    start = {t.id: m.NewIntVar(0, H, f"start_{t.id}") for t in problem.tasks}
    end = {t.id: m.NewIntVar(0, H, f"end_{t.id}") for t in problem.tasks}
    for t in problem.tasks:
        for s in free:
            if (t.id, s) in x:
                m.Add(start[t.id] <= s).OnlyEnforceIf(x[t.id, s])
                m.Add(end[t.id] >= s + 1).OnlyEnforceIf(x[t.id, s])
    for t in problem.tasks:
        for p in t.prerequisites:
            m.Add(end[p] <= start[t.id])
            # a dependent task may only start once its prerequisite is fully placed
            has_any = m.NewBoolVar(f"any_{t.id}_{p}")
            vs = [x[t.id, s] for s in free if (t.id, s) in x]
            if vs:
                m.AddMaxEquality(has_any, vs)
                m.Add(u[p] == 0).OnlyEnforceIf(has_any)

    # daily load, cap, balance and peak
    load = []
    for d in range(days):
        vs = [v for (tid, s), v in x.items() if s // SLOTS_PER_DAY == d]
        ld = m.NewIntVar(0, st.daily_cap_slots, f"load_{d}")
        m.Add(ld == sum(vs)) if vs else m.Add(ld == 0)
        load.append(ld)
    avail_days = sorted({s // SLOTS_PER_DAY for s in free})
    total_need = sum(t.needed_slots for t in problem.tasks)
    target = round(total_need / max(1, len(avail_days)))
    dev = []
    for d in avail_days:
        dv = m.NewIntVar(0, SLOTS_PER_DAY, f"dev_{d}")
        m.Add(dv >= load[d] - target)
        m.Add(dv >= target - load[d])
        dev.append(dv)
    peak = m.NewIntVar(0, st.daily_cap_slots, "peak")
    m.AddMaxEquality(peak, load)

    # recovery: no more than max_hard_run hard slots in any run
    k = st.max_hard_run_slots
    if hard:
        for w in range(0, H - k):
            window = range(w, w + k + 1)
            if all(s in free_set for s in window):
                vs = [x[tid, s] for s in window for tid in hard if (tid, s) in x]
                if len(vs) > k:
                    m.Add(sum(vs) <= k)

    # deadline risk: work placed inside the final risk window
    risk_terms = [v for (tid, s), v in x.items()
                  if s >= problem.task(tid).due_slot - st.risk_window_slots]

    m.Minimize(W_UNSCHEDULED * sum(u.values()) + W_RISK * sum(risk_terms)
               + W_BALANCE * sum(dev) + W_PEAK * peak)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.num_search_workers = workers
    solver.parameters.random_seed = seed
    t0 = time.perf_counter()
    status = solver.Solve(m)
    elapsed = time.perf_counter() - t0

    info = {"status": solver.StatusName(status), "seconds": round(elapsed, 3),
            "variables": len(x)}
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Plan(mode="optimizer", assignment={}, unscheduled={}, info={**info, "failed": True})

    assign = {s: tid for (tid, s), v in x.items() if solver.Value(v)}
    unscheduled = {tid: solver.Value(v) for tid, v in u.items() if solver.Value(v) > 0}
    info["objective"] = solver.ObjectiveValue()
    return Plan(mode="optimizer", assignment=assign, unscheduled=unscheduled, info=info)
