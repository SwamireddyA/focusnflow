"""Pure helpers for shared campus workflows."""


def overlaps(start, end, other_start, other_end):
    """Adjacent sessions are allowed; any positive overlap is a conflict."""
    return start < other_end and other_start < end


def active_session_member(group, uid):
    """A historic acceptance is valid only while the user remains a member."""
    return bool(group) and not group.get('deleting', False) and uid in (group.get('memberIds') or [])


def common_availability(profiles, duration=60, limit=3):
    """Return shared recurring local-time windows on a 30-minute grid."""
    if not profiles or duration <= 0 or limit <= 0:
        return []
    def covers(profile, day, start, end):
        windows = sorted((w.get("startMinute", 0), w.get("endMinute", 0))
                         for w in profile.get("availability", []) if w.get("weekday") == day)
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
