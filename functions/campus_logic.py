"""Pure helpers for shared campus workflows."""


def overlaps(start, end, other_start, other_end):
    """Adjacent sessions are allowed; any positive overlap is a conflict."""
    return start < other_end and other_start < end


def common_availability(profiles, duration=60, limit=3):
    """Return shared recurring local-time windows on a 30-minute grid."""
    if not profiles:
        return []
    results = []
    for day in range(7):
        for start in range(0, 24 * 60 - duration + 1, 30):
            if all(any(w.get("weekday") == day and w.get("startMinute", 0) <= start
                       and w.get("endMinute", 0) >= start + duration
                       for w in profile.get("availability", [])) for profile in profiles):
                results.append({"weekday": day, "startMinute": start, "endMinute": start + duration})
                if len(results) == limit:
                    return results
    return results
