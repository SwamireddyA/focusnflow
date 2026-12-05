"""FocusNFlow Cloud Functions (Python, 2nd gen) owned by Swamireddy Ailuri.

  generate_plan  callable  F7 Featured AI Logic + Master's optimizer
  timer_action   callable  F6 shared, server-authoritative focus timer

Trust boundary: clients may only *request* these actions. Plans and timer
state are written here with the Admin SDK; security rules deny client writes
to users/{uid}/plans/* and .../timer/state.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from firebase_admin import firestore, initialize_app
from firebase_functions import https_fn, options, firestore_fn, scheduler_fn

import plan_adapter
import timer_logic
from campus_logic import active_session_member, common_availability, overlaps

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
        tz_offset = int(data.get("tzOffsetMinutes", 0))
        if not -720 <= tz_offset <= 840:
            raise ValueError("Invalid UTC offset")
        week_start = plan_adapter.parse_week_start(str(data["weekStart"]), tz_offset)
    except (KeyError, ValueError, TypeError, OverflowError):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "weekStart must be YYYY-MM-DD.")

    db = firestore.client()
    user_ref = db.collection("users").document(uid)
    profile = (user_ref.get().to_dict() or {})
    tasks = [{"id": d.id, **d.to_dict()} for d in user_ref.collection("tasks").stream()]
    sessions = []
    for doc in db.collection_group("studySessions").where("acceptedBy", "array_contains", uid).where("status", "==", "accepted").stream():
        group_ref = doc.reference.parent.parent
        group = group_ref.get() if group_ref else None
        if group and group.exists and active_session_member(group.to_dict(), uid):
            sessions.append(doc.to_dict())
    focus_history = [d.to_dict() for d in user_ref.collection("sessions")
                     .order_by("startedAt", direction=firestore.Query.DESCENDING).limit(500).stream()]

    now = datetime.now(timezone.utc)
    problem = plan_adapter.build_problem(profile, tasks, sessions, week_start, now, focus_history)
    result = solve(problem, mode=mode, time_limit_s=5.0)
    if problem["historyEstimatedTaskIds"]:
        result["issues"].append({"code": "HISTORY_ESTIMATE", "severity": "warning",
            "message": "Some missing estimates use your reported completion times for this course; they are suggestions.",
            "taskIds": problem["historyEstimatedTaskIds"]})

    week_id = plan_adapter.plan_week_id(week_start, tz_offset)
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
        if not group.exists or group.to_dict().get("deleting", False) or uid not in (group.to_dict().get("memberIds") or []):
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
                tx.set(check_ref, {"uid": uid, "checkedInAt": firestore.SERVER_TIMESTAMP,
                                   "expiresAt": datetime.now(timezone.utc) + timedelta(hours=2)})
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

    if action not in ("join", "leave", "remove_member", "delete_group", "propose_session", "revise_session", "respond_session"):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Unknown campus action.")
    course_id = _document_id(d.get("courseId"), "course ID")
    group_id = _document_id(d.get("groupId"), "group ID")
    group_ref = db.collection("courses").document(course_id).collection("groups").document(group_id)
    session_ref = None
    start = end = None
    if action in ("propose_session", "revise_session"):
        try:
            start = datetime.fromisoformat(str(d["start"]).replace("Z", "+00:00"))
            end = datetime.fromisoformat(str(d["end"]).replace("Z", "+00:00"))
            if start.tzinfo is None or end.tzinfo is None or start <= datetime.now(timezone.utc) or end <= start:
                raise ValueError()
            if (end - start).total_seconds() > 8 * 3600:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Choose a future session lasting at most eight hours.")
        session_ref = group_ref.collection("studySessions").document(
            _document_id(d.get("sessionId"), "session ID") if action == "revise_session" else None)
    elif action == "respond_session":
        session_ref = group_ref.collection("studySessions").document(_document_id(d.get("sessionId"), "session ID"))
        if not isinstance(d.get("accept"), bool):
            raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Choose accept or decline.")

    @firestore.transactional
    def group_tx(tx):
        group = group_ref.get(transaction=tx)
        profile = user_ref.get(transaction=tx)
        session = session_ref.get(transaction=tx) if action in ("respond_session", "revise_session") else None
        if not group.exists:
            raise https_fn.HttpsError(Err.NOT_FOUND, "Group not found.")
        g = group.to_dict()
        members = list(g.get("memberIds") or [])
        if action == "delete_group":
            if g.get("ownerId") != uid:
                raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only the owner can delete the group.")
            if not g.get("deleting", False):
                tx.update(group_ref, {"deleting": True})
            return {"deleting": True}
        if g.get("deleting", False):
            raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "This group is being deleted.")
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
            remaining = [m for m in members if m != uid]
            if not remaining:
                raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "The last member must delete the group instead.")
            changes = {"memberIds": remaining}
            if g.get("ownerId") == uid:
                changes["ownerId"] = remaining[0]
            tx.update(group_ref, changes)
            return {"joined": False}
        if action == "remove_member":
            target = _document_id(d.get("memberId"), "member ID")
            if g.get("ownerId") != uid:
                raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only the owner can remove members.")
            if target == uid or target not in members:
                raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Choose another current member.")
            tx.update(group_ref, {"memberIds": [m for m in members if m != target]})
            return {"removed": True}
        if action in ("propose_session", "revise_session") or (action == "respond_session" and d["accept"]):
            if action in ("respond_session", "revise_session") and not session.exists:
                raise https_fn.HttpsError(Err.NOT_FOUND, "Session not found.")
            if action == "revise_session" and session.to_dict().get("createdBy") != uid:
                raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only the proposer may revise a session.")
            candidate = {"start": start, "end": end} if action in ("propose_session", "revise_session") else session.to_dict()
            people = members if action in ("propose_session", "revise_session") else [uid]
            # A per-user lock document serializes concurrent accept/propose transactions,
            # including transactions targeting different groups.
            locks = [db.collection("users").document(person).collection("campus").document("scheduleLock") for person in people]
            for lock in locks:
                lock.get(transaction=tx)
            for person in people:
                query = db.collection_group("studySessions").where("acceptedBy", "array_contains", person).where("status", "==", "accepted")
                for existing in query.stream(transaction=tx):
                    if session_ref is not None and existing.reference.path == session_ref.path:
                        continue
                    existing_group_ref = existing.reference.parent.parent
                    existing_group = existing_group_ref.get(transaction=tx) if existing_group_ref else None
                    if not existing_group or not existing_group.exists or not active_session_member(existing_group.to_dict(), person):
                        continue
                    other = existing.to_dict()
                    if other.get("start") and other.get("end") and overlaps(candidate["start"], candidate["end"], other["start"], other["end"]):
                        raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "This time conflicts with an accepted session.")
            for lock in locks:
                tx.set(lock, {"updatedAt": firestore.SERVER_TIMESTAMP})
        if action == "propose_session":
            tx.set(session_ref, {"title": str(d.get("title") or "Study session")[:100],
                               "start": start, "end": end, "createdBy": uid,
                               "acceptedBy": [uid], "status": "accepted",
                               "createdAt": firestore.SERVER_TIMESTAMP})
            return {"sessionId": session_ref.id, "notifyMembers": [m for m in members if m != uid]}
        if action == "revise_session":
            old = session.to_dict()
            history = list(old.get("history") or [])
            if len(history) >= 50:
                raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Revision limit reached.")
            history.append({"start": old["start"], "end": old["end"], "acceptedBy": old.get("acceptedBy", [])})
            tx.update(session_ref, {"start": start, "end": end, "acceptedBy": [uid], "history": history,
                                    "updatedAt": firestore.SERVER_TIMESTAMP})
            return {"sessionId": session_ref.id}
        if not session.exists:
            raise https_fn.HttpsError(Err.NOT_FOUND, "Session not found.")
        accepted = list((session.to_dict() or {}).get("acceptedBy") or [])
        accepted = [m for m in accepted if m != uid]
        if d["accept"]:
            accepted.append(uid)
        tx.update(session_ref, {"acceptedBy": accepted})
        return {"accepted": d["accept"]}

    result = group_tx(db.transaction())
    if action == "delete_group":
        # Keep the marked parent until every child collection is removed, so
        # an interrupted operation can be retried by the owner.
        for collection in group_ref.collections():
            db.recursive_delete(collection)
        group_ref.delete()
        return {"deleted": True}
    result.pop("notifyMembers", None)
    return result


@https_fn.on_call(region=REGION, max_instances=20)
def server_clock(req: https_fn.CallableRequest) -> dict:
    """Return current server time for a client clock-offset estimate."""
    _uid(req)
    return {"epochSeconds": time.time()}


@https_fn.on_call(region=REGION, max_instances=20)
def group_contacts(req: https_fn.CallableRequest) -> dict:
    """Expose opted-in contact information only to members of the same group."""
    uid = _uid(req)
    data = req.data if isinstance(req.data, dict) else {}
    course = _document_id(data.get("courseId"), "course ID")
    group_id = _document_id(data.get("groupId"), "group ID")
    db = firestore.client()
    group = db.collection("courses").document(course).collection("groups").document(group_id).get()
    members = (group.to_dict() or {}).get("memberIds", []) if group.exists else []
    if not group.exists or not active_session_member(group.to_dict(), uid):
        raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only group members can view contacts.")
    contacts = []
    for member in members:
        profile = db.collection("users").document(member).get().to_dict() or {}
        item = {"uid": member, "displayName": profile.get("displayName", "Group member")}
        if (profile.get("contactPrefs") or {}).get("showEmail") is True:
            item["email"] = profile.get("email", "")
        contacts.append(item)
    return {"contacts": contacts}


@https_fn.on_call(region=REGION, max_instances=20)
def group_availability(req: https_fn.CallableRequest) -> dict:
    """Return shared recurring windows without exposing individual schedules."""
    uid = _uid(req)
    data = req.data if isinstance(req.data, dict) else {}
    course = _document_id(data.get("courseId"), "course ID")
    group_id = _document_id(data.get("groupId"), "group ID")
    db = firestore.client()
    group = db.collection("courses").document(course).collection("groups").document(group_id).get()
    members = (group.to_dict() or {}).get("memberIds", []) if group.exists else []
    if not group.exists or not active_session_member(group.to_dict(), uid):
        raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only group members can view common availability.")
    profiles = [db.collection("users").document(member).get().to_dict() or {} for member in members]
    return {"slots": common_availability(profiles)}


def _notify_group(event, sender, title, body):
    """Best-effort FCM alert with one delivery attempt per Firestore event."""
    from firebase_admin import messaging
    from google.api_core.exceptions import AlreadyExists
    import hashlib

    db = firestore.client()
    # Creating the marker atomically prevents a retried trigger from sending twice.
    marker = db.collection("notificationEvents").document(hashlib.sha256(event.id.encode()).hexdigest())
    try:
        marker.create({"createdAt": firestore.SERVER_TIMESTAMP})
    except AlreadyExists:
        return
    try:
        course, group_id = event.params["courseId"], event.params["groupId"]
        group = db.collection("courses").document(course).collection("groups").document(group_id).get()
        if not group.exists or group.to_dict().get("deleting", False):
            return
        tokens = set()
        for member in group.to_dict().get("memberIds", []):
            if member == sender:
                continue
            profile = db.collection("users").document(member).get().to_dict() or {}
            tokens.update(profile.get("fcmTokens", []))
        if tokens:
            messaging.send_each_for_multicast(messaging.MulticastMessage(
                tokens=list(tokens)[:500], notification=messaging.Notification(title=title, body=body),
                data={"courseId": course, "groupId": group_id}))
    except Exception:
        # Permit a trigger retry when the attempt raises. A send may already
        # have reached a device, so retries can still result in duplicates.
        marker.delete()
        raise


@firestore_fn.on_document_created(document="courses/{courseId}/groups/{groupId}/messages/{messageId}", region=REGION, retry=True)
def notify_group_message(event: firestore_fn.Event[firestore_fn.DocumentSnapshot | None]) -> None:
    if event.data:
        _notify_group(event, event.data.to_dict().get("senderId"), "New group message", "A group member sent a message.")


@firestore_fn.on_document_created(document="courses/{courseId}/groups/{groupId}/studySessions/{sessionId}", region=REGION, retry=True)
def notify_new_session(event: firestore_fn.Event[firestore_fn.DocumentSnapshot | None]) -> None:
    if event.data:
        _notify_group(event, event.data.to_dict().get("createdBy"), "New study session", "Your group scheduled a study session.")


@firestore_fn.on_document_updated(document="courses/{courseId}/groups/{groupId}/studySessions/{sessionId}", region=REGION, retry=True)
def notify_session_revision(event: firestore_fn.Event[firestore_fn.Change[firestore_fn.DocumentSnapshot] | None]) -> None:
    if not event.data:
        return
    before, after = event.data.before.to_dict(), event.data.after.to_dict()
    if before.get("start") != after.get("start") or before.get("end") != after.get("end"):
        _notify_group(event, after.get("createdBy"), "Study session changed", "A group session was rescheduled.")


@scheduler_fn.on_schedule(schedule="every 15 minutes", region=REGION)
def expire_room_checkins(event: scheduler_fn.ScheduledEvent) -> None:
    """Release expired check-ins transactionally; repeated runs are harmless."""
    db = firestore.client()
    now = datetime.now(timezone.utc)
    expired = db.collection_group("checkins").where("expiresAt", "<=", now).limit(500).stream()
    for snapshot in expired:
        check_ref = snapshot.reference
        room_ref = check_ref.parent.parent
        if room_ref is None or room_ref.parent.id != "rooms":
            continue
        active_ref = db.collection("users").document(snapshot.id).collection("campus").document("activeRoom")

        @firestore.transactional
        def expire(tx):
            check = check_ref.get(transaction=tx)
            room = room_ref.get(transaction=tx)
            active = active_ref.get(transaction=tx)
            data = check.to_dict() if check.exists else None
            if not data or not data.get("expiresAt") or data["expiresAt"] > now:
                return
            tx.delete(check_ref)
            if active.exists and (active.to_dict() or {}).get("roomId") == room_ref.id:
                tx.delete(active_ref)
            if room.exists:
                tx.update(room_ref, {"occupancy": max(0, int(room.to_dict().get("occupancy", 0)) - 1),
                                     "lastReportAt": firestore.SERVER_TIMESTAMP})
        expire(db.transaction())
