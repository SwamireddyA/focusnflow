"""Convert Firestore documents <-> planner slots (pure functions, unit tested).

Availability is stored on users/{uid} as a weekly pattern:
  availability: [{"weekday": 0..6 (Mon=0), "startMinute": 1020, "endMinute": 1320}, ...]
Tasks are users/{uid}/tasks/{id} with dueAt (timestamp), estHours, difficulty,
prerequisiteIds, status. The plan horizon is 14 days from `week_start`.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any, Dict, Iterable, List

SLOT = timedelta(minutes=30)
HORIZON_DAYS = 14
SLOTS_PER_DAY = 48


def slot_of(ts: datetime, week_start: datetime) -> int:
    return int((ts - week_start) // SLOT)


def time_of(slot: int, week_start: datetime) -> datetime:
    return week_start + slot * SLOT


def availability_slots(pattern: Iterable[Dict[str, int]], week_start: datetime) -> List[int]:
    out = set()
    for w in pattern or []:
        wd, a, b = int(w["weekday"]), int(w["startMinute"]), int(w["endMinute"])
        if not (0 <= wd <= 6 and 0 <= a < b <= 24 * 60 + 6 * 60):   # allow past midnight up to 06:00
            continue
        for week in range(HORIZON_DAYS // 7):
            base = (week * 7 + wd) * SLOTS_PER_DAY
            # Only include full slots inside the declared window.
            out.update(range(base + (a + 29) // 30, base + b // 30))
    return sorted(s for s in out if 0 <= s < HORIZON_DAYS * SLOTS_PER_DAY)


def session_slots(sessions: Iterable[Dict[str, Any]], week_start: datetime) -> List[int]:
    out = set()
    for s in sessions:
        if s["end"] <= s["start"]:
            continue
        a = slot_of(s["start"], week_start)
        # Ceil the exclusive end to the grid. Subtracting one second misses
        # the final slot when an end timestamp has fractional seconds.
        end_delta = s["end"] - week_start
        b = -(-end_delta // SLOT)
        out.update(range(max(0, a), min(HORIZON_DAYS * SLOTS_PER_DAY, b)))
    return sorted(out)


def build_problem(profile: Dict[str, Any], tasks: List[Dict[str, Any]],
                  sessions: List[Dict[str, Any]], week_start: datetime, now: datetime,
                  focus_history: List[Dict[str, Any]] | None = None) -> Dict[str, Any]:
    open_tasks = [t for t in tasks if t.get("status", "open") != "done" and t["dueAt"] > now]
    # Only completed, explicitly reported whole-task durations inform defaults.
    # Require three distinct completed tasks in the same course; user estimates win.
    task_by_id = {t["id"]: t for t in tasks}
    completed_ids = {t["id"] for t in tasks if t.get("status") == "done"}
    per_task: Dict[str, float] = {}
    for entry in focus_history or []:
        tid, minutes = entry.get("taskId"), entry.get("minutes")
        if entry.get("completed") is True and tid in task_by_id and task_by_id[tid].get("status") == "done" and isinstance(minutes, (int, float)) and 0 < minutes <= 300:
            per_task[tid] = min(40.0, per_task.get(tid, 0) + minutes / 60)
    course_hours: Dict[str, List[float]] = {}
    for tid, hours in per_task.items():
        course_hours.setdefault(task_by_id[tid].get("courseId", ""), []).append(hours)
    estimates = {course: median(hours) for course, hours in course_hours.items() if course and len(hours) >= 3}
    first_free = max(0, slot_of(now, week_start) + 1)
    avail = [s for s in availability_slots(profile.get("availability"), week_start) if s >= first_free]
    settings = profile.get("plannerSettings") or {}
    return {
        "tasks": [{"id": t["id"], "courseId": t.get("courseId", ""), "title": t.get("title", ""),
                   "dueSlot": min(slot_of(t["dueAt"], week_start), HORIZON_DAYS * SLOTS_PER_DAY),
                   "hours": t.get("estHours") if t.get("estHours") is not None else estimates.get(t.get("courseId", "")), "difficulty": int(t.get("difficulty", 3)),
                   "prerequisites": [p for p in t.get("prerequisiteIds", []) if p not in completed_ids]} for t in open_tasks],
        "available": avail,
        "blocked": session_slots(sessions, week_start),
        "historyEstimatedTaskIds": [t["id"] for t in open_tasks if t.get("estHours") is None and t.get("courseId", "") in estimates],
        "overdueTaskIds": [t["id"] for t in tasks if t.get("status", "open") != "done" and t["dueAt"] <= now],
        "horizonSlots": HORIZON_DAYS * SLOTS_PER_DAY,
        "settings": {"dailyCapHours": settings.get("dailyCapHours", 6),
                     "maxHardRunMinutes": settings.get("maxHardRunMinutes", 90),
                     "riskWindowHours": settings.get("riskWindowHours", 24)},
    }


def plan_document(result: Dict[str, Any], week_start: datetime) -> Dict[str, Any]:
    return {
        "mode": result["mode"],
        "blocks": [{"taskId": b["taskId"], "start": time_of(b["startSlot"], week_start),
                    "end": time_of(b["endSlot"], week_start)} for b in result["blocks"]],
        "unscheduled": result["unscheduled"],
        "issues": result["issues"],
        "metrics": result["metrics"],
        "fallbackUsed": "fallbackFrom" in (result.get("info") or {}),
        "weekStart": week_start,
    }


def parse_week_start(value: str, tz_offset_minutes: int = 0) -> datetime:
    """'2026-11-30' in the user's local zone -> aware UTC datetime at local midnight."""
    d = datetime.strptime(value, "%Y-%m-%d")
    return (d - timedelta(minutes=tz_offset_minutes)).replace(tzinfo=timezone.utc)


def plan_week_id(week_start: datetime, tz_offset_minutes: int) -> str:
    """Use the local calendar date, matching the Flutter plan document ID."""
    return (week_start + timedelta(minutes=tz_offset_minutes)).strftime("%Y-%m-%d")
