"""FocusNFlow Cloud Functions (Python, 2nd gen) owned by Swamireddy Ailuri.

  generate_plan  callable  F7 Featured AI Logic + Master's optimizer
  timer_action   callable  F6 shared, server-authoritative focus timer

Trust boundary: clients may only *request* these actions. Plans and timer
state are written here with the Admin SDK; security rules deny client writes
to users/{uid}/plans/* and .../timer/state.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from firebase_admin import firestore, initialize_app
from firebase_functions import https_fn, options

import plan_adapter
import timer_logic

initialize_app()
REGION = "us-east1"
Err = https_fn.FunctionsErrorCode


def _uid(req: https_fn.CallableRequest) -> str:
    if req.auth is None:
        raise https_fn.HttpsError(Err.UNAUTHENTICATED, "Sign in first.")
    email = (req.auth.token or {}).get("email", "")
    if not email.endswith(".edu"):
        raise https_fn.HttpsError(Err.PERMISSION_DENIED, "A campus (.edu) account is required.")
    return req.auth.uid


@https_fn.on_call(region=REGION, memory=options.MemoryOption.GB_1, timeout_sec=60, max_instances=10)
def generate_plan(req: https_fn.CallableRequest) -> dict:
    """data: {weekStart: 'YYYY-MM-DD', tzOffsetMinutes: int, mode?: baseline|heuristic|optimizer}"""
    from planner.api import solve  # imported lazily: OR-Tools is heavy on cold start

    uid = _uid(req)
    data = req.data or {}
    mode = data.get("mode", "optimizer")
    if mode not in ("baseline", "heuristic", "optimizer"):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Unknown planner mode.")
    try:
        week_start = plan_adapter.parse_week_start(str(data["weekStart"]), int(data.get("tzOffsetMinutes", 0)))
    except (KeyError, ValueError):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "weekStart must be YYYY-MM-DD.")

    db = firestore.client()
    user_ref = db.collection("users").document(uid)
    profile = (user_ref.get().to_dict() or {})
    tasks = [{"id": d.id, **d.to_dict()} for d in user_ref.collection("tasks").stream()]
    sessions = [d.to_dict() for d in db.collection_group("studySessions")
                .where("acceptedBy", "array_contains", uid).where("status", "==", "accepted").stream()]

    now = datetime.now(timezone.utc)
    problem = plan_adapter.build_problem(profile, tasks, sessions, week_start, now)
    result = solve(problem, mode=mode, time_limit_s=5.0)

    week_id = week_start.strftime("%Y-%m-%d")
    doc = plan_adapter.plan_document(result, week_start)
    doc["generatedAt"] = firestore.SERVER_TIMESTAMP
    # Deterministic document id: a retried call overwrites the same plan (idempotent).
    user_ref.collection("plans").document(week_id).set(doc)
    return {"weekId": week_id, "mode": result["mode"], "metrics": result["metrics"],
            "unscheduled": result["unscheduled"], "issues": result["issues"],
            "fallbackUsed": doc["fallbackUsed"]}


@https_fn.on_call(region=REGION, max_instances=20)
def timer_action(req: https_fn.CallableRequest) -> dict:
    """data: {courseId, groupId, action: start|pause|resume|end, requestId, durationSec?}"""
    uid = _uid(req)
    d = req.data or {}
    for k in ("courseId", "groupId", "action", "requestId"):
        if not isinstance(d.get(k), str) or not d[k]:
            raise https_fn.HttpsError(Err.INVALID_ARGUMENT, f"Missing {k}.")

    db = firestore.client()
    group_ref = db.collection("courses").document(d["courseId"]).collection("groups").document(d["groupId"])
    state_ref = group_ref.collection("timer").document("state")

    @firestore.transactional
    def run(tx):
        group = group_ref.get(transaction=tx)
        if not group.exists or uid not in (group.to_dict().get("memberIds") or []):
            raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only group members can control the timer.")
        snap = state_ref.get(transaction=tx)
        current = snap.to_dict() if snap.exists else None
        try:
            new = timer_logic.apply_action(current, d["action"], time.time(), uid,
                                           d["requestId"], d.get("durationSec"))
        except timer_logic.TimerError as e:
            raise https_fn.HttpsError(Err.FAILED_PRECONDITION, str(e))
        if new is not current and new != current:
            tx.set(state_ref, {**new, "serverUpdatedAt": firestore.SERVER_TIMESTAMP})
        return new

    state = run(db.transaction())
    return {"status": state["status"], "version": state["version"],
            "remainingSec": round(timer_logic.remaining_seconds(state, time.time()))}
