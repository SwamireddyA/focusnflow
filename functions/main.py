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
    if not email.lower().endswith(".edu") or (req.auth.token or {}).get("email_verified") is not True:
        raise https_fn.HttpsError(Err.PERMISSION_DENIED, "A verified campus (.edu) account is required.")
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

def _document_id(value, name):
    if not isinstance(value, str) or not value or len(value) > 100 or "/" in value:
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, f"Invalid {name}.")
    return value


@https_fn.on_call(region=REGION, max_instances=20)
def campus_action(req: https_fn.CallableRequest) -> dict:
    """Transactional room check-in, group membership and study-session actions."""
    uid = _uid(req)
    d = req.data if isinstance(req.data, dict) else {}
    action = d.get("action")
    db = firestore.client()
    user_ref = db.collection("users").document(uid)

    if action in ("check_in", "check_out"):
        room_id = _document_id(d.get("roomId"), "room ID")
        room_ref = db.collection("rooms").document(room_id)
        active_ref = user_ref.collection("campus").document("activeRoom")
        check_ref = room_ref.collection("checkins").document(uid)

        @firestore.transactional
        def room_tx(tx):
            room = room_ref.get(transaction=tx)
            active = active_ref.get(transaction=tx)
            check = check_ref.get(transaction=tx)
            if not room.exists:
                raise https_fn.HttpsError(Err.NOT_FOUND, "Room not found.")
            current = (active.to_dict() or {}).get("roomId") if active.exists else None
            details = room.to_dict()
            count = int(details.get("occupancy", 0))
            capacity = int(details.get("capacity", 0))
            if action == "check_in":
                if current == room_id and check.exists:
                    return {"roomId": room_id}
                if current:
                    raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Check out of your current room first.")
                if capacity <= 0 or count >= capacity:
                    raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "This room is full.")
                tx.set(check_ref, {"uid": uid, "checkedInAt": firestore.SERVER_TIMESTAMP})
                tx.set(active_ref, {"roomId": room_id})
                tx.update(room_ref, {"occupancy": count + 1, "lastReportAt": firestore.SERVER_TIMESTAMP})
            else:
                if current != room_id or not check.exists:
                    raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "You are not checked in here.")
                tx.delete(check_ref)
                tx.delete(active_ref)
                tx.update(room_ref, {"occupancy": max(0, count - 1), "lastReportAt": firestore.SERVER_TIMESTAMP})
            return {"roomId": room_id if action == "check_in" else None}

        return room_tx(db.transaction())

    if action not in ("join", "leave", "propose_session", "respond_session"):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Unknown campus action.")
    course_id = _document_id(d.get("courseId"), "course ID")
    group_id = _document_id(d.get("groupId"), "group ID")
    group_ref = db.collection("courses").document(course_id).collection("groups").document(group_id)
    session_ref = None
    start = end = None
    if action == "propose_session":
        try:
            start = datetime.fromisoformat(str(d["start"]).replace("Z", "+00:00"))
            end = datetime.fromisoformat(str(d["end"]).replace("Z", "+00:00"))
            if start.tzinfo is None or end.tzinfo is None or start <= datetime.now(timezone.utc) or end <= start:
                raise ValueError()
            if (end - start).total_seconds() > 8 * 3600:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Choose a future session lasting at most eight hours.")
        session_ref = group_ref.collection("studySessions").document()
    elif action == "respond_session":
        session_ref = group_ref.collection("studySessions").document(_document_id(d.get("sessionId"), "session ID"))
        if not isinstance(d.get("accept"), bool):
            raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Choose accept or decline.")

    @firestore.transactional
    def group_tx(tx):
        group = group_ref.get(transaction=tx)
        profile = user_ref.get(transaction=tx)
        session = session_ref.get(transaction=tx) if action == "respond_session" else None
        if not group.exists:
            raise https_fn.HttpsError(Err.NOT_FOUND, "Group not found.")
        g = group.to_dict()
        members = list(g.get("memberIds") or [])
        if action == "join":
            if not profile.exists or course_id not in (profile.to_dict().get("enrolledCourseIds") or []):
                raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Enroll in this course first.")
            if uid not in members:
                if len(members) >= int(g.get("maxSize", 0)):
                    raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "This group is full.")
                tx.update(group_ref, {"memberIds": members + [uid]})
            return {"joined": True}
        if uid not in members:
            raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only group members can do this.")
        if action == "leave":
            if g.get("ownerId") == uid:
                raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "The group owner cannot leave.")
            tx.update(group_ref, {"memberIds": [m for m in members if m != uid]})
            return {"joined": False}
        if action == "propose_session":
            tx.set(session_ref, {"title": str(d.get("title") or "Study session")[:100],
                               "start": start, "end": end, "createdBy": uid,
                               "acceptedBy": [uid], "status": "accepted",
                               "createdAt": firestore.SERVER_TIMESTAMP})
            return {"sessionId": session_ref.id, "notifyMembers": [m for m in members if m != uid]}
        if not session.exists:
            raise https_fn.HttpsError(Err.NOT_FOUND, "Session not found.")
        accepted = list((session.to_dict() or {}).get("acceptedBy") or [])
        accepted = [m for m in accepted if m != uid]
        if d["accept"]:
            accepted.append(uid)
        tx.update(session_ref, {"acceptedBy": accepted})
        return {"accepted": d["accept"]}

    result = group_tx(db.transaction())
    # Notifications are best effort; the persisted session remains authoritative.
    targets = result.pop("notifyMembers", [])
    if targets:
        from firebase_admin import messaging
        tokens = []
        for member in targets:
            profile = db.collection("users").document(member).get()
            tokens.extend((profile.to_dict() or {}).get("fcmTokens", []) if profile.exists else [])
        if tokens:
            try:
                messaging.send_each_for_multicast(messaging.MulticastMessage(
                    tokens=tokens[:500],
                    notification=messaging.Notification(title="New study session", body="Your group proposed a study session."),
                    data={"courseId": course_id, "groupId": group_id}))
            except Exception:
                pass
    return result


@https_fn.on_call(region=REGION, max_instances=20)
def server_clock(req: https_fn.CallableRequest) -> dict:
    """Return current server time for a client clock-offset estimate."""
    _uid(req)
    return {"epochSeconds": time.time()}
