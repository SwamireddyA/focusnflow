from datetime import datetime, timedelta, timezone

import pytest

import plan_adapter as pa
from timer_logic import TimerError, apply_action, remaining_seconds


def test_plan_week_id_uses_local_date_for_both_utc_offset_directions():
    for offset in (240, -300, 0, 840):
        week = pa.parse_week_start("2026-12-07", offset)
        assert pa.plan_week_id(week, offset) == "2026-12-07"


def test_availability_excludes_partial_half_hour_slots():
    week = datetime(2026, 12, 7, tzinfo=timezone.utc)
    slots = pa.availability_slots([{"weekday": 0, "startMinute": 491, "endMinute": 559}], week)
    assert slots == [17, 353]


def test_overdue_open_tasks_are_reported_without_blocking_future_work():
    now = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
    tasks = [
        {"id": "late", "dueAt": now, "status": "open"},
        {"id": "future", "dueAt": now + timedelta(days=1), "status": "open", "prerequisiteIds": ["done", "unknown"]},
        {"id": "done", "dueAt": now - timedelta(days=1), "status": "done"},
    ]
    problem = pa.build_problem({}, tasks, [], now.replace(hour=0), now)
    assert problem["overdueTaskIds"] == ["late"]
    assert [task["id"] for task in problem["tasks"]] == ["future"]
    assert problem["tasks"][0]["prerequisites"] == ["unknown"]


# ---------- shared timer (F6 / Must-Solve C4) ----------

def test_start_pause_resume_end_keeps_correct_remaining_time():
    s = apply_action(None, "start", 1000, "u1", "r1", 25 * 60)
    assert remaining_seconds(s, 1000 + 60) == 24 * 60
    s = apply_action(s, "pause", 1060, "u2", "r2")
    assert remaining_seconds(s, 1060 + 300) == 24 * 60          # frozen while paused
    s = apply_action(s, "resume", 1360, "u1", "r3")
    assert remaining_seconds(s, 1360 + 60) == 23 * 60
    s = apply_action(s, "end", 1500, "u1", "r4")
    assert s["status"] == "ended" and remaining_seconds(s, 1600) == 0


def test_duplicate_request_is_idempotent():
    s1 = apply_action(None, "start", 1000, "u1", "r1", 1500)
    s2 = apply_action(s1, "pause", 1100, "u1", "r2")
    again = apply_action(s2, "pause", 1200, "u1", "r2")         # same requestId delivered twice
    assert again == s2


def test_reconnecting_client_gets_same_answer_from_server_fields():
    s = apply_action(None, "start", 0, "u1", "r1", 1800)
    # a device offline for 30 s simply recomputes from state + server time
    assert remaining_seconds(s, 30) == 1770


@pytest.mark.parametrize("state_action,bad", [(None, "pause"), (None, "resume"), (None, "end")])
def test_invalid_transitions_rejected(state_action, bad):
    with pytest.raises(TimerError):
        apply_action(state_action, bad, 0, "u", "r")


def test_second_start_while_running_rejected_and_duration_bounds():
    s = apply_action(None, "start", 0, "u", "r1", 600)
    with pytest.raises(TimerError):
        apply_action(s, "start", 10, "u", "r2", 600)
    with pytest.raises(TimerError):
        apply_action(None, "start", 0, "u", "r3", 60)            # below 5 minutes
    with pytest.raises(TimerError):
        apply_action(None, "start", 0, "u", "r4", 4 * 3600)      # above 3 hours


@pytest.mark.parametrize("duration", [None, True, "600", 600.5, {}, float("nan")])
def test_timer_rejects_malformed_duration(duration):
    with pytest.raises(TimerError):
        apply_action(None, "start", 0, "u", "r", duration)


def test_expired_timer_can_be_restarted():
    s = apply_action(None, "start", 0, "u", "r1", 300)
    s = apply_action(s, "start", 400, "u", "r2", 300)
    assert s["status"] == "running" and s["startedAt"] == 400


# ---------- Firestore <-> slots adapter ----------

WS = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)   # Mon 00:00 in New York


def test_parse_week_start_new_york():
    assert pa.parse_week_start("2026-11-30", -300) == WS


def test_weekly_availability_repeats_for_two_weeks():
    slots = pa.availability_slots([{"weekday": 0, "startMinute": 17 * 60, "endMinute": 19 * 60}], WS)
    assert slots == list(range(34, 38)) + list(range(7 * 48 + 34, 7 * 48 + 38))


def test_build_problem_drops_done_and_past_tasks_and_past_slots():
    now = WS + timedelta(days=1, hours=18)
    tasks = [
        {"id": "a", "dueAt": WS + timedelta(days=3), "estHours": 2, "difficulty": 2, "status": "open"},
        {"id": "b", "dueAt": WS + timedelta(days=3), "estHours": 2, "status": "done"},
        {"id": "c", "dueAt": WS + timedelta(hours=2), "estHours": 1},
    ]
    p = pa.build_problem({"availability": [{"weekday": d, "startMinute": 1020, "endMinute": 1320} for d in range(7)]},
                         tasks, [], WS, now)
    assert [t["id"] for t in p["tasks"]] == ["a"]
    assert min(p["available"]) > pa.slot_of(now, WS)


def test_session_slots_block_group_time():
    sess = [{"start": WS + timedelta(hours=18), "end": WS + timedelta(hours=19, minutes=30)}]
    assert pa.session_slots(sess, WS) == [36, 37, 38]


def test_session_slots_block_fractional_overlap_and_allow_adjacent_slots():
    start = WS + timedelta(hours=18)
    assert pa.session_slots([{"start": start, "end": start + timedelta(minutes=30)}], WS) == [36]
    assert pa.session_slots([{"start": start, "end": start + timedelta(minutes=30, microseconds=1)}], WS) == [36, 37]
    assert pa.session_slots([{"start": start, "end": start}], WS) == []


def test_missing_estimate_uses_course_history_only_after_three_completed_tasks():
    tasks = [{"id": str(i), "courseId": "CSC", "dueAt": WS + timedelta(days=4),
              "status": "done", "estHours": 1} for i in range(3)]
    tasks += [{"id": "open", "courseId": "CSC", "dueAt": WS + timedelta(days=4),
               "status": "open", "estHours": None}]
    history = [{"taskId": str(i), "minutes": minutes, "completed": True}
               for i, minutes in enumerate((60, 120, 180))]
    profile = {"availability": [{"weekday": 0, "startMinute": 60, "endMinute": 600}]}
    problem = pa.build_problem(profile, tasks, [], WS, WS, history)
    assert problem["tasks"][0]["hours"] == 2
    assert problem["historyEstimatedTaskIds"] == ["open"]
    insufficient = pa.build_problem(profile, tasks, [], WS, WS, history[:2])
    assert insufficient["tasks"][0]["hours"] is None
    tasks[-1]["estHours"] = 4
    explicit = pa.build_problem(profile, tasks, [], WS, WS, history)
    assert explicit["tasks"][0]["hours"] == 4
    assert explicit["historyEstimatedTaskIds"] == []
