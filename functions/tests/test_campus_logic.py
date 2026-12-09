from datetime import datetime, timedelta, timezone

from campus_logic import overlaps, common_availability, active_session_member, session_is_open


def test_session_overlap_boundaries():
    start = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    end = start + timedelta(hours=1)
    assert overlaps(start, end, start + timedelta(minutes=30), end + timedelta(hours=1))
    assert overlaps(start, end, start, end)
    assert not overlaps(start, end, end, end + timedelta(hours=1))
    assert not overlaps(start, end, start - timedelta(hours=1), start)


def test_session_changes_require_an_active_future_session():
    now = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    valid = {"status": "accepted", "start": now + timedelta(hours=1), "end": now + timedelta(hours=2)}
    assert session_is_open(valid, now)
    assert not session_is_open({**valid, "status": "cancelled"}, now)
    assert not session_is_open({**valid, "start": now}, now)
    assert not session_is_open({**valid, "end": now}, now)
    assert not session_is_open({**valid, "start": datetime(2026, 12, 11)}, now)


def test_old_session_acceptance_requires_current_group_membership():
    assert active_session_member({'memberIds': ['alice']}, 'alice')
    assert not active_session_member({'memberIds': ['alice']}, 'bob')
    assert not active_session_member(None, 'alice')
    assert not active_session_member({'memberIds': ['alice'], 'deleting': True}, 'alice')


def test_common_availability_requires_all_members_and_complete_hour():
    def profile(start, end):
        return {"availability": [{"weekday": 0, "startMinute": start, "endMinute": end}]}
    assert common_availability([profile(540, 720), profile(600, 660)]) == [
        {"weekday": 0, "startMinute": 600, "endMinute": 660}
    ]
    assert common_availability([profile(540, 600), profile(600, 660)]) == []
    assert common_availability([profile(540, 720), {}]) == []


def test_common_availability_handles_adjacent_windows_and_gaps():
    profile = {"availability": [
        {"weekday": 0, "startMinute": 540, "endMinute": 570},
        {"weekday": 0, "startMinute": 570, "endMinute": 600},
    ]}
    assert common_availability([profile]) == [{"weekday": 0, "startMinute": 540, "endMinute": 600}]
    profile["availability"][1]["startMinute"] = 580
    assert common_availability([profile]) == []
    assert common_availability([profile], limit=0) == []


def test_common_availability_carries_overnight_into_next_day_and_week():
    night_owl = {"availability": [{"weekday": 6, "startMinute": 1410, "endMinute": 1530}]}
    monday = {"availability": [{"weekday": 0, "startMinute": 0, "endMinute": 60}]}
    assert common_availability([night_owl, monday]) == [
        {"weekday": 0, "startMinute": 0, "endMinute": 60}
    ]

    # The onboarding grid also represents Sunday 00:00–02:00 Monday as
    # a Sunday window starting at minute 1440.
    night_owl["availability"][0].update(startMinute=1440, endMinute=1560)
    assert common_availability([night_owl, monday]) == [
        {"weekday": 0, "startMinute": 0, "endMinute": 60}
    ]


def test_common_availability_ignores_malformed_windows():
    profile = {"availability": [{"weekday": 0, "startMinute": None, "endMinute": 90},
                                {"weekday": 0, "startMinute": -30, "endMinute": 90}]}
    assert common_availability([profile]) == []
