"""Non-AI baseline: deadline-first sorting.

Sort tasks by due date and fill the earliest free slots. It ignores
prerequisites, the daily cap and recovery breaks - exactly what a student
does with a to-do list sorted by due date. Used as the comparison point.
"""
from __future__ import annotations

from .models import Plan, Problem


def deadline_first(problem: Problem) -> Plan:
    free = problem.free_slots()
    used: dict = {}
    unscheduled = {}
    for t in sorted(problem.tasks, key=lambda t: (t.due_slot, t.id)):
        need = t.needed_slots
        for s in free:
            if need == 0:
                break
            if s < t.due_slot and s not in used:
                used[s] = t.id
                need -= 1
        if need:
            unscheduled[t.id] = need
    return Plan(mode="baseline", assignment=used, unscheduled=unscheduled)
