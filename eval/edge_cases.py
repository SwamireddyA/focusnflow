"""Hand-written edge and constraint cases (fixed, reproducible).

E1-E5 are the proposal's edge cases; C1-C5 are the FOC-G1 / FOC-G2
missing-or-conflicting-constraint cases.
"""
SPD = 48


def win(day, h1, h2):
    return list(range(day * SPD + int(h1 * 2), day * SPD + int(h2 * 2)))


def evenings(days, h1=17, h2=22):
    out = []
    for d in range(days):
        out += win(d, h1, h2)
    return out


def due(day, hour=23.5):
    return day * SPD + int(hour * 2)


def T(i, due_slot, hours, diff=3, pre=None, title=None):
    return {"id": i, "courseId": "CSC6360", "title": title or i, "dueSlot": due_slot,
            "hours": hours, "difficulty": diff, "prerequisites": pre or []}


CASES = [
    {"id": "E1", "name": "Deadline cluster: 5 tasks due the same night",
     "problem": {"tasks": [T(f"q{i}", due(4), 2.5, 3) for i in range(5)],
                 "available": evenings(7), "horizonSlots": 7 * SPD}},
    {"id": "E2", "name": "Zero free time before the deadline",
     "problem": {"tasks": [T("lab", due(1), 2, 2)], "available": win(2, 17, 22) + win(3, 17, 22),
                 "horizonSlots": 7 * SPD}},
    {"id": "E3", "name": "Task added the night before (due in 3 h, needs 2 h)",
     "problem": {"tasks": [T("quiz", due(0, 23), 2, 2), T("essay", due(5), 4, 3)],
                 "available": win(0, 20, 23) + evenings(6)[10:], "horizonSlots": 7 * SPD}},
    {"id": "E4", "name": "Prerequisite chain of four tasks",
     "problem": {"tasks": [T("read", due(6), 2, 2), T("notes", due(6), 1.5, 2, ["read"]),
                           T("hw", due(6), 3, 3, ["notes"]), T("review", due(6), 1, 2, ["hw"])],
                 "available": evenings(7), "horizonSlots": 7 * SPD}},
    {"id": "E5", "name": "More work than availability",
     "problem": {"tasks": [T("proj", due(3), 14, 4), T("hw", due(2), 4, 3)],
                 "available": evenings(3), "horizonSlots": 7 * SPD}},
    {"id": "C1", "name": "Missing estimate (difficulty 4, hours blank)",
     "problem": {"tasks": [T("paper", due(5), None, 4)], "available": evenings(7), "horizonSlots": 7 * SPD}},
    {"id": "C2", "name": "Missing availability",
     "problem": {"tasks": [T("hw", due(5), 3, 3)], "available": [], "horizonSlots": 7 * SPD}},
    {"id": "C3", "name": "Prerequisite cycle",
     "problem": {"tasks": [T("a", due(5), 2, 2, ["b"]), T("b", due(5), 2, 2, ["a"])],
                 "available": evenings(7), "horizonSlots": 7 * SPD}},
    {"id": "C4", "name": "Conflicting deadlines: prerequisite due after dependent",
     "problem": {"tasks": [T("lecture-notes", due(5), 2, 2), T("hw", due(2), 3, 3, ["lecture-notes"])],
                 "available": evenings(7), "horizonSlots": 7 * SPD}},
    {"id": "C5", "name": "Finals week: hard tasks, same deadline, recovery breaks needed (FOC-G2 demo)",
     "problem": {"tasks": [T("os-final-prep", due(2), 5, 5), T("algo-final-prep", due(2), 5, 5),
                           T("mobile-demo", due(2), 3, 4)],
                 "available": win(0, 9, 17) + win(1, 9, 17), "horizonSlots": 4 * SPD,
                 "settings": {"dailyCapHours": 6, "maxHardRunMinutes": 90}}},
]
