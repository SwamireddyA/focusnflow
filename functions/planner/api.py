"""JSON entry point shared by the Cloud Function and the evaluation harness.

Input (all times in 30-minute slots from the start of the plan week):
{
  "tasks": [{"id", "courseId", "title", "dueSlot", "hours", "difficulty", "prerequisites"}],
  "available": [slot, ...],
  "blocked": [slot, ...],               # accepted group sessions
  "horizonSlots": 672,
  "settings": {"dailyCapHours", "maxHardRunMinutes", "riskWindowHours"}
}
"""
from __future__ import annotations

from typing import Any, Dict

from .baseline import deadline_first
from .heuristic import slack_heuristic
from .metrics import evaluate
from .models import Plan, Problem, Settings, Task
from .optimizer import cp_sat
from .validation import has_errors, validate

MODES = ("baseline", "heuristic", "optimizer")


def problem_from_dict(d: Dict[str, Any]) -> Problem:
    s = d.get("settings") or {}
    settings = Settings(
        daily_cap_hours=float(s.get("dailyCapHours", 6.0)),
        max_hard_run_minutes=int(s.get("maxHardRunMinutes", 90)),
        risk_window_hours=int(s.get("riskWindowHours", 24)),
    )
    tasks = [Task(id=str(t["id"]), course_id=str(t.get("courseId", "")), title=str(t.get("title", "")),
                  due_slot=int(t["dueSlot"]), hours=t.get("hours"), difficulty=int(t.get("difficulty", 3)),
                  prerequisites=[str(p) for p in t.get("prerequisites", [])])
             for t in d.get("tasks", [])]
    return Problem(tasks=tasks, available=set(int(x) for x in d.get("available", [])),
                   blocked=set(int(x) for x in d.get("blocked", [])),
                   horizon_slots=int(d.get("horizonSlots", 14 * 48)), settings=settings)


def plan_problem(problem: Problem, mode: str = "optimizer", time_limit_s: float = 5.0, seed: int = 0) -> Plan:
    """Validate, run the requested planner, fall back if the optimizer fails."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    problem, issues = validate(problem)
    if has_errors(issues):
        return Plan(mode=mode, assignment={}, unscheduled={t.id: t.needed_slots for t in problem.tasks},
                    issues=issues, info={"blocked": True})
    if mode == "baseline":
        plan = deadline_first(problem)
    elif mode == "heuristic":
        plan = slack_heuristic(problem)
    else:
        plan = cp_sat(problem, time_limit_s=time_limit_s, seed=seed)
        if plan.info.get("failed"):
            fallback = slack_heuristic(problem)
            fallback.info = {**plan.info, "fallbackFrom": "optimizer"}
            plan = fallback
    plan.issues = issues + plan.issues
    return plan


def plan_to_dict(problem: Problem, plan: Plan) -> Dict[str, Any]:
    return {
        "mode": plan.mode,
        "blocks": plan.blocks(),
        "unscheduled": [{"taskId": k, "hours": v / 2} for k, v in plan.unscheduled.items()],
        "issues": [{"code": i.code, "severity": i.severity, "message": i.message, "taskIds": i.task_ids}
                   for i in plan.issues],
        "metrics": evaluate(problem, plan) if not plan.info.get("blocked") else None,
        "info": plan.info,
    }


def solve(d: Dict[str, Any], mode: str = "optimizer", time_limit_s: float = 5.0) -> Dict[str, Any]:
    problem = problem_from_dict(d)
    plan = plan_problem(problem, mode, time_limit_s)
    return plan_to_dict(problem, plan)
