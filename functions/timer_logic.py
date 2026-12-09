"""Server-authoritative shared focus timer (pure logic, no Firebase imports).

State stored at courses/{c}/groups/{g}/timer/state and written ONLY by the
`timer_action` Cloud Function. Clients never count time themselves; they
compute remaining time from these fields plus their server-time offset:

  remaining = durationSec - (now - startedAt - pausedTotalSec - currentPause)

Idempotency: every client request carries a requestId. If the same id is
delivered twice (retry, double tap, duplicate trigger) the second delivery
returns the stored state unchanged.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

MAX_RECENT = 20
MIN_DURATION = 5 * 60
MAX_DURATION = 3 * 60 * 60


class TimerError(ValueError):
    """Invalid action for the current state (mapped to FAILED_PRECONDITION)."""


def idle_state() -> Dict[str, Any]:
    return {"status": "idle", "durationSec": 0, "startedAt": None, "pausedAt": None,
            "pausedTotalSec": 0, "pauseCount": 0, "version": 0, "updatedBy": None,
            "recentRequestIds": []}


def remaining_seconds(state: Dict[str, Any], now: float) -> float:
    if state["status"] in ("idle", "ended"):
        return 0.0
    paused_now = (now - state["pausedAt"]) if state["status"] == "paused" else 0.0
    elapsed = now - state["startedAt"] - state["pausedTotalSec"] - paused_now
    return max(0.0, state["durationSec"] - elapsed)


def apply_action(state: Optional[Dict[str, Any]], action: str, now: float, uid: str,
                 request_id: str, duration_sec: Optional[int] = None) -> Dict[str, Any]:
    """Return the new state. `now` is server time in seconds (never client time)."""
    s = dict(state or idle_state())
    recent = list(s.get("recentRequestIds") or [])
    if request_id in recent:
        return s                                    # duplicate delivery: no change

    # a running timer that has run out is treated as ended
    if s["status"] == "running" and remaining_seconds(s, now) <= 0:
        s["status"] = "ended"

    if action == "start":
        if s["status"] in ("running", "paused"):
            raise TimerError("A timer is already active for this group.")
        if (not isinstance(duration_sec, int) or isinstance(duration_sec, bool)
                or not MIN_DURATION <= duration_sec <= MAX_DURATION):
            raise TimerError("Duration must be between 5 and 180 minutes.")
        s.update(status="running", durationSec=duration_sec, startedAt=now, pausedAt=None,
                 pausedTotalSec=0, pauseCount=0)
    elif action == "pause":
        if s["status"] != "running":
            raise TimerError("Only a running timer can be paused.")
        s.update(status="paused", pausedAt=now, pauseCount=s["pauseCount"] + 1)
    elif action == "resume":
        if s["status"] != "paused":
            raise TimerError("Only a paused timer can be resumed.")
        s.update(status="running", pausedTotalSec=s["pausedTotalSec"] + (now - s["pausedAt"]), pausedAt=None)
    elif action == "end":
        if s["status"] not in ("running", "paused"):
            raise TimerError("No active timer to end.")
        s.update(status="ended", pausedAt=None)
    else:
        raise TimerError(f"Unknown action '{action}'.")

    s["version"] = s.get("version", 0) + 1
    s["updatedBy"] = uid
    s["recentRequestIds"] = (recent + [request_id])[-MAX_RECENT:]
    return s
