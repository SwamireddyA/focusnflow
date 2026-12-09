"""Unit tests for the planner: normal, boundary, invalid and failure cases."""
import pytest

from planner.api import plan_problem, plan_to_dict, solve
from planner.baseline import deadline_first
from planner.heuristic import slack_heuristic
from planner.metrics import evaluate
from planner.models import SLOTS_PER_DAY, Problem, Settings, Task
from planner.optimizer import cp_sat


def test_partial_estimate_requires_a_full_slot():
    assert Task(id="a", course_id="C", due_slot=10, hours=1.01).needed_slots == 3
    assert Task(id="b", course_id="C", due_slot=10, hours=1.5).needed_slots == 3
    assert Task(id="c", course_id="C", due_slot=10, hours=0.1).needed_slots == 1


def test_unknown_prerequisite_blocks_repeated_planning():
    problem = Problem(tasks=[Task(id="child", course_id="C", due_slot=24, hours=1,
                                  prerequisites=["missing"])], available={2, 3}, horizon_slots=48)
    for _ in range(2):
        plan = plan_problem(problem, mode="heuristic")
        assert plan.assignment == {}
        assert any(issue.code == "UNKNOWN_PREREQ" and issue.severity == "error"
                   for issue in plan.issues)


def window(day, start_h, end_h):
    return set(range(day * SLOTS_PER_DAY + start_h * 2, day * SLOTS_PER_DAY + end_h * 2))


def evenings(days=7, start_h=17, end_h=22):
    s = set()
    for d in range(days):
        s |= window(d, start_h, end_h)
    return s


def due(day, hour=23):
    return day * SLOTS_PER_DAY + hour * 2


def simple_problem():
    return Problem(
        tasks=[Task("hw", "c1", due(3), 3, 2), Task("read", "c1", due(2), 2, 1),
               Task("proj", "c2", due(6), 8, 4)],
        available=evenings(), horizon_slots=7 * SLOTS_PER_DAY)


@pytest.mark.parametrize("planner", [deadline_first, slack_heuristic, cp_sat])
def test_all_work_placed_when_capacity_is_enough(planner):
    p = simple_problem()
    plan = planner(p)
    m = evaluate(p, plan)
    assert m["unscheduled_h"] == 0
    assert all(s in p.available for s in plan.assignment)


@pytest.mark.parametrize("planner", [slack_heuristic, cp_sat])
def test_smart_planners_have_zero_conflicts(planner):
    p = simple_problem()
    assert evaluate(p, planner(p))["conflicts"] == 0


def test_baseline_ignores_prerequisites_but_heuristic_respects_them():
    tasks = [Task("read", "c", due(5), 2, 2), Task("hw", "c", due(2), 2, 2, prerequisites=["read"])]
    p = Problem(tasks=tasks, available=evenings(), horizon_slots=7 * SLOTS_PER_DAY)
    base = deadline_first(p)
    assert evaluate(p, base)["prereq_violations"] == 1
    assert max(base.slots_of("read")) > min(base.slots_of("hw"))       # baseline does hw first
    h = slack_heuristic(p)
    assert max(h.slots_of("read")) < min(h.slots_of("hw"))
    o = cp_sat(p)
    assert max(o.slots_of("read")) < min(o.slots_of("hw"))


def test_daily_cap_is_respected():
    p = Problem(tasks=[Task("big", "c", due(6), 20, 3)], available=evenings(7, 8, 22),
                horizon_slots=7 * SLOTS_PER_DAY, settings=Settings(daily_cap_hours=4))
    for planner in (slack_heuristic, cp_sat):
        assert evaluate(p, planner(p))["cap_violations"] == 0


def test_recovery_break_after_90_minutes_of_hard_work():
    p = Problem(tasks=[Task("hard", "c", due(1), 3, 5)], available=window(0, 9, 13),
                horizon_slots=2 * SLOTS_PER_DAY)
    for planner in (slack_heuristic, cp_sat):
        plan = planner(p)
        assert evaluate(p, plan)["recovery_violations"] == 0
        assert plan.unscheduled == {}


def test_overloaded_week_reports_unscheduled_not_conflicts():
    p = Problem(tasks=[Task("a", "c", due(1), 10, 3)], available=window(0, 18, 21),
                horizon_slots=2 * SLOTS_PER_DAY)
    for planner in (slack_heuristic, cp_sat):
        plan = planner(p)
        m = evaluate(p, plan)
        assert m["conflicts"] == 0
        assert m["unscheduled_h"] == pytest.approx(7.0)


def test_missing_estimate_uses_difficulty_default_and_warns():
    p = Problem(tasks=[Task("x", "c", due(4), None, 4)], available=evenings(),
                horizon_slots=7 * SLOTS_PER_DAY)
    plan = plan_problem(p, "heuristic")
    assert any(i.code == "MISSING_ESTIMATE" for i in plan.issues)
    assert len(plan.assignment) == 10  # 5 h default for difficulty 4


def test_missing_availability_blocks_planning():
    p = Problem(tasks=[Task("x", "c", due(4), 2, 2)], available=set())
    plan = plan_problem(p, "optimizer")
    assert plan.info.get("blocked")
    assert any(i.code == "NO_AVAILABILITY" for i in plan.issues)


def test_prerequisite_cycle_is_detected():
    tasks = [Task("a", "c", due(4), 1, 2, ["b"]), Task("b", "c", due(4), 1, 2, ["a"])]
    plan = plan_problem(Problem(tasks=tasks, available=evenings()), "optimizer")
    assert any(i.code == "PREREQ_CYCLE" for i in plan.issues)
    assert plan.assignment == {}


def test_conflicting_deadlines_warn_and_still_plan():
    tasks = [Task("first", "c", due(5), 2, 2), Task("second", "c", due(2), 2, 2, ["first"])]
    plan = plan_problem(Problem(tasks=tasks, available=evenings(), horizon_slots=7 * SLOTS_PER_DAY), "optimizer")
    assert any(i.code == "CONFLICTING_DEADLINES" for i in plan.issues)
    assert max(plan.slots_of("first")) < min(plan.slots_of("second"))


def test_blocked_group_sessions_are_not_used():
    p = simple_problem()
    p.blocked = window(0, 17, 22)
    for planner in (deadline_first, slack_heuristic, cp_sat):
        assert not set(planner(p).assignment) & p.blocked


def test_solve_json_round_trip():
    d = {"tasks": [{"id": "t1", "dueSlot": due(2), "hours": 1.5, "difficulty": 2}],
         "available": sorted(evenings(3)), "horizonSlots": 3 * SLOTS_PER_DAY}
    out = solve(d, "optimizer", 2.0)
    assert out["metrics"]["feasible"] == 1
    assert sum(b["endSlot"] - b["startSlot"] for b in out["blocks"]) == 3


def test_optimizer_balances_load_better_than_baseline():
    p = Problem(tasks=[Task(f"t{i}", "c", due(6), 3, 2) for i in range(4)],
                available=evenings(7, 9, 22), horizon_slots=7 * SLOTS_PER_DAY)
    assert evaluate(p, cp_sat(p))["balance_std_h"] < evaluate(p, deadline_first(p))["balance_std_h"]
