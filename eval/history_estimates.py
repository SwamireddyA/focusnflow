"""Deterministic synthetic scenarios for course-history estimates.

Run from the repository root: python3 eval/history_estimates.py
This tests estimation error only; it is not evidence of real-student outcomes.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'functions'))
from plan_adapter import build_problem


def evaluate():
    week = datetime(2026, 12, 7, tzinfo=timezone.utc)
    # training durations and independently specified target task duration, in hours
    cases = [([1, 2, 3], 2), ([1, 1, 1], 4), ([2, 3, 4], 3),
             ([1, 2, 5], 4), ([3, 4, 5], 2)]
    result = []
    for observed, target in cases:
        tasks = [{'id': str(i), 'courseId': 'C', 'status': 'done',
                  'dueAt': week + timedelta(days=3)} for i in range(3)]
        tasks.append({'id': 'target', 'courseId': 'C', 'status': 'open',
                      'dueAt': week + timedelta(days=3), 'difficulty': 3, 'estHours': None})
        history = [{'taskId': str(i), 'minutes': int(hours * 60), 'completed': True}
                   for i, hours in enumerate(observed)]
        estimate = build_problem({}, tasks, [], week, week, history)['tasks'][0]['hours']
        result.append((estimate, target, abs(estimate - target), abs(3 - target)))
    return result


if __name__ == '__main__':
    results = evaluate()
    for i, (estimate, target, history_error, default_error) in enumerate(results, 1):
        print(f'{i}: estimate={estimate:g} target={target:g} history_error={history_error:g} default_error={default_error:g}')
    print(f'mean absolute error: history={sum(r[2] for r in results)/len(results):.2f} h; '
          f'difficulty default={sum(r[3] for r in results)/len(results):.2f} h')
