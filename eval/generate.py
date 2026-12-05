"""Generate the fixed synthetic evaluation set (no real student data).

40 personas per seed, 5 each of 8 archetypes, over a 14-day horizon.
Run:  python eval/generate.py            -> eval/data/personas_seed{1..5}.json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

SPD = 48                     # 30-min slots per day
HORIZON_DAYS = 14
ARCHETYPES = ["steady", "heavy", "finals_cluster", "part_time_worker",
              "night_owl", "prereq_chains", "noisy_estimates", "sparse_availability"]
COURSES = ["CSC6360", "CSC6520", "CSC6850", "MATH6010"]
HOURS_BY_DIFF = {1: (1, 2), 2: (1.5, 3), 3: (2, 5), 4: (4, 8), 5: (6, 12)}


def win(day, h1, h2):
    """Slots for day `day` from hour h1 to h2 (h2 may exceed 24 = after midnight)."""
    a = day * SPD + int(h1 * 2)
    b = day * SPD + int(h2 * 2)
    return [s for s in range(a, b) if 0 <= s < HORIZON_DAYS * SPD]


def availability(kind: str, rng: random.Random):
    slots = set()
    for d in range(HORIZON_DAYS):
        weekend = d % 7 in (5, 6)
        if kind == "part_time_worker":
            slots |= set(win(d, 9, 13) if d % 7 == 5 else ([] if weekend else win(d, 20, 23)))
        elif kind == "night_owl":
            slots |= set(win(d, 21, 26))
        elif kind == "sparse_availability":
            if d % 7 in (1, 3):
                slots |= set(win(d, 17, 21))
            if d % 7 == 6:
                slots |= set(win(d, 12, 16))
        else:
            slots |= set(win(d, 10, 16) if weekend else win(d, 17, 22))
    if kind not in ("sparse_availability",):          # random personal gaps
        for _ in range(rng.randint(1, 4)):
            d = rng.randrange(HORIZON_DAYS)
            slots -= set(win(d, 0, 24))
    return sorted(slots)


def tasks_for(kind: str, rng: random.Random):
    n = {"heavy": rng.randint(10, 13), "sparse_availability": rng.randint(4, 6)}.get(kind, rng.randint(6, 9))
    tasks = []
    for i in range(n):
        diff = rng.choices([1, 2, 3, 4, 5], weights=[1, 3, 4, 2, 1])[0]
        lo, hi = HOURS_BY_DIFF[diff]
        hours = round(rng.uniform(lo, hi) * 2) / 2
        if kind == "heavy":
            hours = round(hours * 1.3 * 2) / 2
        if kind == "finals_cluster":
            due_day = rng.randint(9, 11)
        else:
            due_day = rng.randint(1, HORIZON_DAYS - 1)
        t = {"id": f"t{i}", "courseId": rng.choice(COURSES), "title": f"Task {i}",
             "dueSlot": due_day * SPD + 47, "hours": hours, "difficulty": diff, "prerequisites": []}
        if kind == "noisy_estimates" and rng.random() < 0.4:
            t["hours"] = None                     # student left the estimate blank
        tasks.append(t)
    if kind in ("prereq_chains", "heavy"):
        tasks.sort(key=lambda t: t["dueSlot"])
        for j in range(1, len(tasks)):
            if rng.random() < 0.45:
                tasks[j]["prerequisites"] = [tasks[j - 1]["id"]]
    return tasks


def group_sessions(avail, rng):
    blocked = []
    for _ in range(rng.randint(0, 3)):
        if len(avail) < 4:
            break
        s = rng.choice(avail[:-4])
        blocked += [s, s + 1, s + 2, s + 3]           # 2-hour accepted group session
    return sorted(set(blocked) & set(avail))


def generate(seed: int):
    rng = random.Random(seed)
    personas = []
    for k, kind in enumerate(ARCHETYPES):
        for j in range(5):
            avail = availability(kind, rng)
            personas.append({
                "id": f"s{seed}-{kind}-{j}", "archetype": kind,
                "problem": {"tasks": tasks_for(kind, rng), "available": avail,
                            "blocked": group_sessions(avail, rng),
                            "horizonSlots": HORIZON_DAYS * SPD}})
    return personas


if __name__ == "__main__":
    out = Path(__file__).parent / "data"
    out.mkdir(exist_ok=True)
    seeds = [int(a) for a in sys.argv[1:]] or [1, 2, 3, 4, 5]
    for sd in seeds:
        (out / f"personas_seed{sd}.json").write_text(json.dumps(generate(sd)))
        print("wrote", out / f"personas_seed{sd}.json")
