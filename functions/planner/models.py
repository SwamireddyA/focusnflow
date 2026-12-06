"""Data model for the FocusNFlow study planner.

Time is discretised into 30-minute slots counted from the start of the
planning horizon (slot 0 = Monday 00:00 of the plan week). A day therefore
holds 48 slots. Working in slots keeps every planner (baseline, heuristic and
CP-SAT optimizer) on exactly the same grid so their results are comparable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from typing import Dict, List, Optional, Set

SLOT_MINUTES = 30
SLOTS_PER_HOUR = 60 // SLOT_MINUTES
SLOTS_PER_DAY = 24 * SLOTS_PER_HOUR

# Default effort (hours) when a student leaves the estimate empty.
# These are documented assumptions, not measurements (see docs/evaluation.md).
DEFAULT_HOURS_BY_DIFFICULTY = {1: 1.0, 2: 2.0, 3: 3.0, 4: 5.0, 5: 8.0}


@dataclass
class Task:
    id: str
    course_id: str
    due_slot: int                      # task must be finished before this slot
    hours: Optional[float]             # student estimate; None = missing
    difficulty: int = 3                # 1 (easy) .. 5 (hard)
    prerequisites: List[str] = field(default_factory=list)
    title: str = ""

    @property
    def needed_slots(self) -> int:
        hrs = self.hours if self.hours is not None else DEFAULT_HOURS_BY_DIFFICULTY[self.difficulty]
        # A partial slot still requires a whole slot; rounding down would
        # falsely report that a task received its full estimated study time.
        return max(1, ceil(hrs * SLOTS_PER_HOUR))


@dataclass
class Settings:
    """Non-medical productivity assumptions. All are configurable (Remote Config)."""
    daily_cap_hours: float = 6.0       # max study hours per day
    hard_difficulty: int = 4           # difficulty >= this counts as a "hard" block
    max_hard_run_minutes: int = 90     # after this much hard work, a break slot is required
    risk_window_hours: int = 24        # finishing inside this window before a due date = "at risk"

    @property
    def daily_cap_slots(self) -> int:
        return int(self.daily_cap_hours * SLOTS_PER_HOUR)

    @property
    def max_hard_run_slots(self) -> int:
        return max(1, self.max_hard_run_minutes // SLOT_MINUTES)

    @property
    def risk_window_slots(self) -> int:
        return self.risk_window_hours * SLOTS_PER_HOUR


@dataclass
class Problem:
    tasks: List[Task]
    available: Set[int]                # slots the student said they are free
    blocked: Set[int] = field(default_factory=set)  # accepted group sessions etc.
    horizon_slots: int = 14 * SLOTS_PER_DAY
    settings: Settings = field(default_factory=Settings)

    def free_slots(self) -> List[int]:
        return sorted(s for s in self.available if s not in self.blocked and 0 <= s < self.horizon_slots)

    def task(self, task_id: str) -> Task:
        for t in self.tasks:
            if t.id == task_id:
                return t
        raise KeyError(task_id)


@dataclass
class Issue:
    code: str          # e.g. MISSING_ESTIMATE, PREREQ_CYCLE, NO_AVAILABILITY
    severity: str      # "error" stops planning, "warning" is shown to the user
    message: str
    task_ids: List[str] = field(default_factory=list)


@dataclass
class Plan:
    mode: str                                   # baseline | heuristic | optimizer
    assignment: Dict[int, str]                  # slot -> task id
    unscheduled: Dict[str, int]                 # task id -> slots that did not fit
    issues: List[Issue] = field(default_factory=list)
    info: Dict[str, object] = field(default_factory=dict)

    def slots_of(self, task_id: str) -> List[int]:
        return sorted(s for s, t in self.assignment.items() if t == task_id)

    def blocks(self) -> List[Dict[str, object]]:
        """Merge consecutive slots of the same task into study blocks."""
        out: List[Dict[str, object]] = []
        for s in sorted(self.assignment):
            t = self.assignment[s]
            if out and out[-1]["taskId"] == t and out[-1]["endSlot"] == s:
                out[-1]["endSlot"] = s + 1
            else:
                out.append({"taskId": t, "startSlot": s, "endSlot": s + 1})
        return out
