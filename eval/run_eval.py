"""3-way evaluation: deadline-first baseline vs slack heuristic vs CP-SAT optimizer.

Run from the repo root:
    python eval/generate.py          # once; datasets are committed
    python eval/run_eval.py          # writes eval/results/*

Every planner is scored by the same evaluator (functions/planner/metrics.py).
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "functions"))

from planner.api import plan_problem, problem_from_dict  # noqa: E402
from planner.metrics import evaluate  # noqa: E402

sys.path.insert(0, str(ROOT / "eval"))
from edge_cases import CASES  # noqa: E402

MODES = ["baseline", "heuristic", "optimizer"]
KEYS = ["feasible", "conflicts", "unscheduled_h", "balance_std_h", "max_day_h", "deadline_risk"]
TIME_LIMIT = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
OUT = ROOT / "eval" / "results"


def run_one(problem_dict, mode):
    problem = problem_from_dict(json.loads(json.dumps(problem_dict)))
    t0 = time.perf_counter()
    plan = plan_problem(problem, mode, TIME_LIMIT)
    ms = (time.perf_counter() - t0) * 1000
    if plan.info.get("blocked"):
        return None, plan, ms
    return evaluate(problem, plan), plan, ms


def halve_availability(p):
    days = sorted({s // 48 for s in p["available"]})
    keep = set(days[::2])
    q = json.loads(json.dumps(p))
    q["available"] = [s for s in p["available"] if s // 48 in keep]
    q["blocked"] = [s for s in p.get("blocked", []) if s // 48 in keep]
    return q


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    seed_files = sorted((ROOT / "eval" / "data").glob("personas_seed*.json"))
    for f in seed_files:
        seed = int(f.stem.split("seed")[1])
        for persona in json.loads(f.read_text()):
            for scenario, prob in (("normal", persona["problem"]),
                                   ("half_availability", halve_availability(persona["problem"]))):
                if scenario == "half_availability" and seed != 1:
                    continue
                for mode in MODES:
                    m, plan, ms = run_one(prob, mode)
                    rows.append({"seed": seed, "persona": persona["id"], "archetype": persona["archetype"],
                                 "scenario": scenario, "mode": mode, "ms": round(ms, 1),
                                 "solver": plan.info.get("status", ""),
                                 "fallback": int("fallbackFrom" in plan.info), **(m or {})})
            print(f"seed {seed}: {persona['id']}", flush=True)

    with open(OUT / "per_scenario.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # mean per seed, then mean and spread across seeds
    summary = []
    for scenario in ("normal", "half_availability"):
        for mode in MODES:
            per_seed = defaultdict(lambda: defaultdict(list))
            for r in rows:
                if r["scenario"] == scenario and r["mode"] == mode:
                    for k in KEYS + ["ms"]:
                        per_seed[r["seed"]][k].append(r[k])
            line = {"scenario": scenario, "mode": mode, "seeds": len(per_seed),
                    "scenarios": sum(len(v["ms"]) for v in per_seed.values())}
            for k in KEYS + ["ms"]:
                means = [statistics.mean(v[k]) for v in per_seed.values()]
                line[k] = round(statistics.mean(means), 3)
                line[k + "_sd"] = round(statistics.pstdev(means), 3) if len(means) > 1 else 0.0
            summary.append(line)
    with open(OUT / "summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(summary)

    # by archetype (seed 1..5, normal) for error analysis
    arch = []
    for a in sorted({r["archetype"] for r in rows}):
        for mode in MODES:
            rs = [r for r in rows if r["archetype"] == a and r["mode"] == mode and r["scenario"] == "normal"]
            arch.append({"archetype": a, "mode": mode,
                         **{k: round(statistics.mean(r[k] for r in rs), 3) for k in KEYS}})
    with open(OUT / "by_archetype.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(arch[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(arch)

    # edge and constraint cases
    edge = []
    for c in CASES:
        for mode in MODES:
            m, plan, ms = run_one(c["problem"], mode)
            edge.append({"case": c["id"], "name": c["name"], "mode": mode,
                         "issues": ";".join(sorted({i.code for i in plan.issues})) or "-",
                         "planned": "no (blocked)" if m is None else "yes",
                         **({k: m[k] for k in KEYS} if m else {k: "" for k in KEYS}),
                         "recovery_violations": m["recovery_violations"] if m else "",
                         "prereq_violations": m["prereq_violations"] if m else ""})
    with open(OUT / "edge_cases.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(edge[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(edge)
    print("done:", len(rows), "planner runs")


if __name__ == "__main__":
    main()
