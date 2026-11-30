"""Input checks run before any planner.

Handles the "missing or conflicting constraints" cases required by FOC-G1:
missing estimates, missing availability, unknown or cyclic prerequisites,
and prerequisites whose own deadline is later than the dependent task.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from .models import DEFAULT_HOURS_BY_DIFFICULTY, Issue, Problem


def _find_cycle(graph: Dict[str, List[str]]) -> List[str]:
    """Return one prerequisite cycle as a list of task ids, or [] if none."""
    WHITE, GREY, BLACK = 0, 1, 2
    color = {n: WHITE for n in graph}
    stack: List[str] = []

    def visit(n: str) -> List[str]:
        color[n] = GREY
        stack.append(n)
        for m in graph.get(n, []):
            if color.get(m) == GREY:
                return stack[stack.index(m):] + [m]
            if color.get(m) == WHITE:
                found = visit(m)
                if found:
                    return found
        stack.pop()
        color[n] = BLACK
        return []

    for n in graph:
        if color[n] == WHITE:
            cyc = visit(n)
            if cyc:
                return cyc
    return []


def validate(problem: Problem) -> Tuple[Problem, List[Issue]]:
    issues: List[Issue] = []
    ids = {t.id for t in problem.tasks}

    if len({t.id for t in problem.tasks}) != len(problem.tasks):
        issues.append(Issue("DUPLICATE_TASK", "error", "Two tasks share the same id."))

    for t in problem.tasks:
        if t.difficulty not in DEFAULT_HOURS_BY_DIFFICULTY:
            issues.append(Issue("BAD_DIFFICULTY", "warning",
                                f"Difficulty {t.difficulty} is outside 1-5; using 3.", [t.id]))
            t.difficulty = 3
        if t.hours is None or t.hours <= 0:
            issues.append(Issue("MISSING_ESTIMATE", "warning",
                                f"No estimate for '{t.title or t.id}'; assumed "
                                f"{DEFAULT_HOURS_BY_DIFFICULTY[t.difficulty]} h from difficulty.", [t.id]))
            t.hours = None
        unknown = [p for p in t.prerequisites if p not in ids]
        if unknown:
            issues.append(Issue("UNKNOWN_PREREQ", "warning",
                                f"Ignored unknown prerequisite(s) {unknown}.", [t.id]))
            t.prerequisites = [p for p in t.prerequisites if p in ids]
        if t.due_slot <= 0:
            issues.append(Issue("DUE_IN_PAST", "error", "Due date is not in the future.", [t.id]))

    graph = {t.id: list(t.prerequisites) for t in problem.tasks}
    cycle = _find_cycle(graph)
    if cycle:
        issues.append(Issue("PREREQ_CYCLE", "error",
                            "Prerequisites form a loop: " + " -> ".join(cycle), cycle))

    by_id = {t.id: t for t in problem.tasks}
    for t in problem.tasks:
        for p in t.prerequisites:
            if by_id[p].due_slot > t.due_slot:
                issues.append(Issue("CONFLICTING_DEADLINES", "warning",
                                    f"'{p}' must come first but is due after '{t.id}'.", [p, t.id]))

    if not problem.free_slots():
        issues.append(Issue("NO_AVAILABILITY", "error", "No free time is set; add availability to get a plan."))

    return problem, issues


def has_errors(issues: List[Issue]) -> bool:
    return any(i.severity == "error" for i in issues)
