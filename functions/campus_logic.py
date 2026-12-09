"""Pure helpers for shared campus workflows."""

from datetime import datetime


def overlaps(start, end, other_start, other_end):
    """Adjacent sessions are allowed; any positive overlap is a conflict."""
    return start < other_end and other_start < end


def active_session_member(group, uid):
    """A historic acceptance is valid only while the user remains a member."""
    return bool(group) and not group.get('deleting', False) and uid in (group.get('memberIds') or [])


def session_is_open(session, now):
    """Only a valid future, active session can be accepted or revised."""
    if not isinstance(session, dict) or session.get("status") != "accepted":
        return False
    start, end = session.get("start"), session.get("end")
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        return False
    if start.utcoffset() is None or end.utcoffset() is None:
        return False
    return now < start < end


def common_availability(profiles, duration=60, limit=3):
    """Return shared recurring local-time windows on a 30-minute grid."""
    if not profiles or duration <= 0 or limit <= 0:
        return []
    def covers(profile, day, start, end):
        windows = []
        for w in profile.get("availability") or []:
            if not isinstance(w, dict):
                continue
            weekday, left, right = w.get("weekday"), w.get("startMinute"), w.get("endMinute")
            if (not all(isinstance(v, int) and not isinstance(v, bool) for v in (weekday, left, right))
                    or not 0 <= weekday <= 6 or not 0 <= left < right <= 1800):
                continue
            if weekday == day and left < 1440:
                windows.append((left, min(right, 1440)))
            if weekday == (day - 1) % 7 and right > 1440:
                windows.append((max(0, left - 1440), right - 1440))
        windows.sort()
        cursor = start
        for left, right in windows:
            if left > cursor:
                break
            if right > cursor:
                cursor = right
            if cursor >= end:
                return True
        return False
    results = []
    for day in range(7):
        for start in range(0, 24 * 60 - duration + 1, 30):
            if all(covers(profile, day, start, start + duration) for profile in profiles):
                results.append({"weekday": day, "startMinute": start, "endMinute": start + duration})
                if len(results) == limit:
                    return results
    return results
