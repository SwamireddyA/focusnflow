"""FocusNFlow Cloud Functions (Python, 2nd gen) owned by Swamireddy Ailuri.

  generate_plan  callable  F7 Featured AI Logic + Master's optimizer
  timer_action   callable  F6 shared, server-authoritative focus timer

Trust boundary: clients may only *request* these actions. Plans and timer
state are written here with the Admin SDK; security rules deny client writes
to users/{uid}/plans/* and .../timer/state.
"""
from __future__ import annotations

import time
import os
import logging
from datetime import datetime, timedelta, timezone

from firebase_admin import firestore, initialize_app
from firebase_functions import https_fn, options, firestore_fn, scheduler_fn
from google.auth.credentials import AnonymousCredentials

import plan_adapter
import timer_logic
from campus_logic import active_session_member, common_availability, overlaps, session_is_open

if (os.environ.get('GCLOUD_PROJECT') == 'demo-focusnflow'
        and os.environ.get('FIRESTORE_EMULATOR_HOST')
        and os.environ.get('FIREBASE_AUTH_EMULATOR_HOST')):
    # CI has no Google ADC. Anonymous credentials are valid only for this
    # isolated emulator project; production still uses platform credentials.
    initialize_app(AnonymousCredentials(), {'projectId': 'demo-focusnflow'})
else:
    initialize_app()
REGION = "us-east1"
Err = https_fn.FunctionsErrorCode


def _callable_int(value):
    """Accept an integer or the protobuf Int64Value JSON sent by Flutter callables."""
    if isinstance(value, dict):
        if set(value) != {'@type', 'value'} or value['@type'] != 'type.googleapis.com/google.protobuf.Int64Value':
            raise ValueError('Invalid callable integer')
        value = value['value']
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError('Invalid callable integer')
    if isinstance(value, str) and (not value or not value.lstrip('-').isdigit()):
        raise ValueError('Invalid callable integer')
    return int(value)


def _run_transaction(operation, db):
    """Turn an exhausted Firestore retry into a client-visible retry hint."""
    try:
        return operation(db.transaction())
    except ValueError as exc:
        if "Failed to commit transaction in" not in str(exc):
            raise
        raise https_fn.HttpsError(Err.ABORTED, "Concurrent change. Please try again.") from exc


def _uid(req: https_fn.CallableRequest) -> str:
    if req.auth is None:
        raise https_fn.HttpsError(Err.UNAUTHENTICATED, "Sign in first.")
    email = (req.auth.token or {}).get("email", "")
    if not email.lower().endswith(".edu") or (req.auth.token or {}).get("email_verified") is not True:
        raise https_fn.HttpsError(Err.PERMISSION_DENIED, "A verified campus (.edu) account is required.")
    return req.auth.uid


def _active_uid(req: https_fn.CallableRequest) -> str:
    uid = _uid(req)
    if firestore.client().collection("accountDeletions").document(uid).get().exists:
        raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Account deletion is in progress.")
    return uid


def _assert_active_in_transaction(db, tx, uid):
    marker = db.collection("accountDeletions").document(uid).get(transaction=tx)
    if marker.exists:
        raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Account deletion is in progress.")


def _finish_account_deletion(ref):
    """Lease cleanup so retries and a second callable do not run together."""
    import account_deletion

    db = firestore.client()
    now = datetime.now(timezone.utc)

    @firestore.transactional
    def claim(tx):
        snap = ref.get(transaction=tx)
        if not snap.exists:
            return False
        data = snap.to_dict()
        if data.get("state") == "done" or data.get("leaseUntil", now) > now:
            return False
        tx.update(ref, {"state": "working", "leaseUntil": now + timedelta(minutes=10),
                        "attempts": int(data.get("attempts", 0)) + 1})
        return True

    if not claim(db.transaction()):
        return
    try:
        account_deletion.purge_account(db, ref.id)
    except Exception:
        ref.update({"state": "pending", "leaseUntil": datetime.now(timezone.utc) + timedelta(minutes=5)})
        raise
    ref.update({"state": "done", "leaseUntil": datetime.now(timezone.utc),
                "finishedAt": firestore.SERVER_TIMESTAMP})


@https_fn.on_call(region=REGION, timeout_sec=540, max_instances=5)
def delete_account(req: https_fn.CallableRequest) -> dict:
    """Request irreversible account deletion with a recent verified sign-in."""
    from google.api_core.exceptions import AlreadyExists

    uid = _uid(req)
    token_time = (req.auth.token or {}).get("auth_time")
    if not isinstance(token_time, (int, float)) or time.time() - token_time > 600 or token_time > time.time() + 60:
        raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Sign out and sign in again before deleting your account.")
    ref = firestore.client().collection("accountDeletions").document(uid)
    try:
        ref.create({"state": "pending", "createdAt": firestore.SERVER_TIMESTAMP,
                    "leaseUntil": datetime.now(timezone.utc), "attempts": 0})
    except AlreadyExists:
        pass
    try:
        _finish_account_deletion(ref)
    except Exception:
        # The durable marker remains and the scheduled worker will resume.
        return {"deletionRequested": True, "cleanupPending": True}
    return {"deletionRequested": True, "cleanupPending": False}


@scheduler_fn.on_schedule(schedule="every 5 minutes", region=REGION)
def retry_account_deletions(event: scheduler_fn.ScheduledEvent) -> None:
    """Complete account cleanup after a callable crash or transient error."""
    import logging
    db = firestore.client()
    for state in ("pending", "working"):
        for snapshot in db.collection("accountDeletions").where("state", "==", state).limit(500).stream():
            try:
                _finish_account_deletion(snapshot.reference)
            except Exception:
                logging.exception("Account cleanup retry failed")


@https_fn.on_call(region=REGION, memory=options.MemoryOption.GB_1, timeout_sec=60, max_instances=10)
def generate_plan(req: https_fn.CallableRequest) -> dict:
    """data: {weekStart: 'YYYY-MM-DD', tzOffsetMinutes: int, mode?: baseline|heuristic|optimizer}"""
    from planner.api import solve  # imported lazily: OR-Tools is heavy on cold start

    uid = _active_uid(req)
    data = req.data or {}
    mode = data.get("mode", "optimizer")
    if mode not in ("baseline", "heuristic", "optimizer"):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Unknown planner mode.")
    try:
        tz_offset = _callable_int(data.get("tzOffsetMinutes", 0))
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
    if problem["overdueTaskIds"]:
        result["issues"].append({"code": "OVERDUE_TASKS", "severity": "warning",
            "message": "Some unfinished tasks are overdue and were not scheduled. Review their deadlines.",
            "taskIds": problem["overdueTaskIds"]})
    if problem["historyEstimatedTaskIds"]:
        result["issues"].append({"code": "HISTORY_ESTIMATE", "severity": "warning",
            "message": "Some missing estimates use your reported completion times for this course; they are suggestions.",
            "taskIds": problem["historyEstimatedTaskIds"]})

    week_id = plan_adapter.plan_week_id(week_start, tz_offset)
    doc = plan_adapter.plan_document(result, week_start)
    doc["generatedAt"] = firestore.SERVER_TIMESTAMP
    # Deterministic document id: a retried call overwrites the same plan (idempotent).
    if db.collection("accountDeletions").document(uid).get().exists:
        raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "Account deletion is in progress.")
    user_ref.collection("plans").document(week_id).set(doc)
    return {"weekId": week_id, "mode": result["mode"], "metrics": result["metrics"],
            "unscheduled": result["unscheduled"], "issues": result["issues"],
            "fallbackUsed": doc["fallbackUsed"]}


@https_fn.on_call(region=REGION, max_instances=20)
def timer_action(req: https_fn.CallableRequest) -> dict:
    """data: {courseId, groupId, action: start|pause|resume|end, requestId, durationSec?}"""
    uid = _active_uid(req)
    d = req.data or {}
    for k in ("courseId", "groupId", "action", "requestId"):
        if not isinstance(d.get(k), str) or not d[k]:
            raise https_fn.HttpsError(Err.INVALID_ARGUMENT, f"Missing {k}.")
    try:
        duration = _callable_int(d['durationSec']) if 'durationSec' in d else None
    except ValueError:
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Invalid timer duration.")

    db = firestore.client()
    group_ref = db.collection("courses").document(d["courseId"]).collection("groups").document(d["groupId"])
    state_ref = group_ref.collection("timer").document("state")

    @firestore.transactional
    def run(tx):
        _assert_active_in_transaction(db, tx, uid)
        group = group_ref.get(transaction=tx)
        if not group.exists or group.to_dict().get("deleting", False) or uid not in (group.to_dict().get("memberIds") or []):
            raise https_fn.HttpsError(Err.PERMISSION_DENIED, "Only group members can control the timer.")
        snap = state_ref.get(transaction=tx)
        current = snap.to_dict() if snap.exists else None
        try:
            new = timer_logic.apply_action(current, d["action"], time.time(), uid,
                                           d["requestId"], duration)
        except timer_logic.TimerError as e:
            raise https_fn.HttpsError(Err.FAILED_PRECONDITION, str(e))
        if new is not current and new != current:
            tx.set(state_ref, {**new, "serverUpdatedAt": firestore.SERVER_TIMESTAMP})
        return new

    state = _run_transaction(run, db)
    return {"status": state["status"], "version": state["version"],
            "remainingSec": round(timer_logic.remaining_seconds(state, time.time()))}

def _document_id(value, name):
    if not isinstance(value, str) or not value or len(value) > 100 or "/" in value:
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, f"Invalid {name}.")
    return value


@https_fn.on_call(region=REGION, max_instances=20)
def campus_action(req: https_fn.CallableRequest) -> dict:
    """Transactional room check-in, group membership and study-session actions."""
    uid = _active_uid(req)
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
            _assert_active_in_transaction(db, tx, uid)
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

        return _run_transaction(room_tx, db)

    if action not in ("join", "leave", "remove_member", "delete_group", "propose_session", "revise_session", "respond_session"):
        raise https_fn.HttpsError(Err.INVALID_ARGUMENT, "Unknown campus action.")
    course_id = _document_id(d.get("courseId"), "course ID")
    group_id = _document_id(d.get("groupId"), "group ID")
    group_ref = db.collection("courses").document(course_id).collection("groups").document(group_id)
    tombstone_ref = db.collection("courses").document(course_id).collection("deletedGroups").document(group_id)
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
        _assert_active_in_transaction(db, tx, uid)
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
            tx.set(tombstone_ref, {"deletedAt": firestore.SERVER_TIMESTAMP})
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
        if action in ("respond_session", "revise_session"):
            if not session.exists:
                raise https_fn.HttpsError(Err.NOT_FOUND, "Session not found.")
            if not session_is_open(session.to_dict(), datetime.now(timezone.utc)):
                raise https_fn.HttpsError(Err.FAILED_PRECONDITION, "This session is no longer open for changes.")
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

    result = _run_transaction(group_tx, db)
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
    _active_uid(req)
    return {"epochSeconds": time.time()}


@https_fn.on_call(region=REGION, max_instances=20)
def group_contacts(req: https_fn.CallableRequest) -> dict:
    """Expose opted-in contact information only to members of the same group."""
    uid = _active_uid(req)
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
    uid = _active_uid(req)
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


def _deliver_notification(ref, now=None):
    """Claim a queued notification; retry transient failures after a lease expires.

    A process may die after FCM accepts a message and before Firestore records
    success. Such a message can be delivered twice; exactly-once is not possible
    with these two separate services.
    """
    from firebase_admin import messaging
    from notification_logic import retry_delay_seconds

    db = firestore.client()
    now = now or datetime.now(timezone.utc)

    @firestore.transactional
    def claim(tx):
        snap = ref.get(transaction=tx)
        if not snap.exists:
            return None
        data = snap.to_dict()
        if data.get("state") not in ("pending", "sending"):
            return None
        if data.get("nextAttemptAt") and data["nextAttemptAt"] > now:
            return None
        attempts = int(data.get("attempts", 0)) + 1
        # The lease also recovers from a worker that dies after claiming.
        tx.update(ref, {"state": "sending", "attempts": attempts,
                        "nextAttemptAt": now + timedelta(minutes=5)})
        return {**data, "attempts": attempts}

    queued = claim(db.transaction())
    if queued is None:
        return
    group = db.collection("courses").document(queued["courseId"]).collection("groups").document(queued["groupId"]).get()
    if not group.exists or group.to_dict().get("deleting", False):
        ref.update({"state": "done", "tokens": [], "finishedAt": firestore.SERVER_TIMESTAMP})
        return
    members = set(group.to_dict().get("memberIds") or [])
    owners = queued.get("tokenOwners") or {}
    tokens = []
    for token in queued.get("tokens") or []:
        owner = owners.get(token)
        if not owner or owner not in members or db.collection("accountDeletions").document(owner).get().exists:
            continue
        profile = db.collection("users").document(owner).get().to_dict() or {}
        if token in (profile.get("fcmTokens") or []):
            tokens.append(token)
    if not tokens:
        ref.update({"state": "done", "tokens": [], "finishedAt": firestore.SERVER_TIMESTAMP})
        return
    try:
        response = messaging.send_each_for_multicast(messaging.MulticastMessage(
            tokens=tokens, notification=messaging.Notification(
                title=queued["title"], body=queued["body"]),
            data={"courseId": queued["courseId"], "groupId": queued["groupId"]}))
        retry = []
        for token, result in zip(tokens, response.responses):
            if not result.success:
                if isinstance(result.exception, messaging.UnregisteredError):
                    owner = (queued.get("tokenOwners") or {}).get(token)
                    if owner:
                        try:
                            db.collection("users").document(owner).update({
                                "fcmTokens": firestore.ArrayRemove([token])})
                        except Exception:
                            pass  # Account cleanup may have removed this profile.
                else:
                    retry.append(token)
        if len(response.responses) != len(tokens):
            retry = tokens
    except Exception:
        retry = tokens
    if retry and queued["attempts"] < 8:
        ref.update({"state": "pending", "tokens": retry,
                    "nextAttemptAt": datetime.now(timezone.utc) + timedelta(
                        seconds=retry_delay_seconds(queued["attempts"]))})
    else:
        ref.update({"state": "failed" if retry else "done", "tokens": retry,
                    "finishedAt": firestore.SERVER_TIMESTAMP})


def _notify_group(event, sender, title, body, notification_key=None):
    """Persist a notification before sending so a scheduled worker can recover it."""
    from google.api_core.exceptions import AlreadyExists
    import hashlib

    db = firestore.client()
    marker = db.collection("notificationEvents").document(hashlib.sha256((notification_key or event.id).encode()).hexdigest())
    try:
        course, group_id = event.params["courseId"], event.params["groupId"]
        group = db.collection("courses").document(course).collection("groups").document(group_id).get()
        if not group.exists or group.to_dict().get("deleting", False):
            return
        token_owners = {}
        for member in group.to_dict().get("memberIds", []):
            if member == sender:
                continue
            profile = db.collection("users").document(member).get().to_dict() or {}
            for token in profile.get("fcmTokens", []):
                if isinstance(token, str) and token:
                    token_owners[token] = member
        marker.create({"state": "pending", "createdAt": firestore.SERVER_TIMESTAMP,
                       "nextAttemptAt": datetime.now(timezone.utc), "attempts": 0,
                       "tokens": sorted(token_owners)[:500], "tokenOwners": token_owners,
                       "courseId": course,
                       "groupId": group_id, "title": title, "body": body})
    except AlreadyExists:
        pass
    _deliver_notification(marker)


# Reconciliation deliberately ignores pre-rollout records to avoid replaying old alerts.
# A finite lookback and cap keep scans bounded; see SECURITY.md for the gaps.
#
# The floor has to sit at or after the moment this code goes live. Before this
# version, a queue marker was keyed on the raw Firestore trigger event id; this
# version keys it on a deterministic "v2:" key instead. The two key spaces never
# collide, so a record the old code had already notified would be queued a
# second time if reconciliation were allowed to see it. The replay window is
# therefore every source record written between this floor and the rollout.
# Set FNF_RECONCILE_START to the rollout timestamp (RFC 3339, UTC) on each
# deployment to close it; see docs/DEPLOYMENT_CUTOVER.md.
_RECONCILE_START_DEFAULT = datetime(2026, 12, 9, tzinfo=timezone.utc)


def _reconcile_start(raw=None):
    """Resolve the rollout floor, never widening it past the v2 scheme's start."""
    raw = os.environ.get("FNF_RECONCILE_START") if raw is None else raw
    if not raw:
        return _RECONCILE_START_DEFAULT
    try:
        parsed = datetime.fromisoformat(str(raw).strip().replace("Z", "+00:00"))
    except ValueError:
        logging.warning("Ignoring unparsable FNF_RECONCILE_START=%r", raw)
        return _RECONCILE_START_DEFAULT
    if parsed.tzinfo is None:
        logging.warning("Ignoring FNF_RECONCILE_START=%r: no UTC offset", raw)
        return _RECONCILE_START_DEFAULT
    # A floor earlier than the v2 rollout would reintroduce the replay it prevents.
    return max(parsed.astimezone(timezone.utc), _RECONCILE_START_DEFAULT)


NOTIFICATION_RECONCILE_START = _reconcile_start()
NOTIFICATION_LOOKBACK = timedelta(hours=24)
NOTIFICATION_SCAN_LIMIT = 200


def _notification_key(kind, path, version=None):
    if kind == "revision":
        if not isinstance(version, datetime) or version.tzinfo is None:
            return None
        version = version.astimezone(timezone.utc).isoformat(timespec="microseconds")
    else:
        version = ""
    return f"v2:{kind}:{path}:{version}"


def _notify_snapshot(snapshot, kind):
    """Queue an observed source record with a shared trigger/recovery key."""
    from types import SimpleNamespace
    data = snapshot.to_dict() or {}
    ref = snapshot.reference
    parts = ref.path.split("/")
    expected = "messages" if kind == "message" else "studySessions"
    if len(parts) != 6 or parts[0] != "courses" or parts[2] != "groups" or parts[4] != expected:
        return
    if kind == "message" and data.get("deleted") is True:
        return
    stamp = data.get({"message": "sentAt", "session": "createdAt", "revision": "updatedAt"}[kind])
    if not isinstance(stamp, datetime) or stamp.tzinfo is None or stamp < NOTIFICATION_RECONCILE_START:
        return
    if kind == "revision" and not data.get("history"):
        return
    key = _notification_key(kind, ref.path, stamp)
    if key is None:
        return
    titles = {"message": ("New group message", "A group member sent a message."),
              "session": ("New study session", "Your group scheduled a study session."),
              "revision": ("Study session changed", "A group session was rescheduled.")}
    sender = data.get("senderId" if kind == "message" else "createdBy")
    event = SimpleNamespace(id=key, params={"courseId": parts[1], "groupId": parts[3]})
    _notify_group(event, sender, *titles[kind], notification_key=key)


def _reconcile_notifications(db, now=None):
    """Recover recent surviving source documents, bounded per type and run."""
    from google.cloud.firestore_v1.base_query import FieldFilter
    now = now or datetime.now(timezone.utc)
    since = max(NOTIFICATION_RECONCILE_START, now - NOTIFICATION_LOOKBACK)
    for collection, field, kind in (("messages", "sentAt", "message"),
                                    ("studySessions", "createdAt", "session"),
                                    ("studySessions", "updatedAt", "revision")):
        try:
            query = (db.collection_group(collection)
                     .where(filter=FieldFilter(field, ">=", since))
                     .order_by(field, direction="DESCENDING").limit(NOTIFICATION_SCAN_LIMIT))
            for snapshot in query.stream():
                try:
                    _notify_snapshot(snapshot, kind)
                except Exception:
                    logging.exception("Notification reconciliation record failed")
        except Exception:
            logging.exception("Notification reconciliation query failed for %s", kind)


@scheduler_fn.on_schedule(schedule="every 5 minutes", region=REGION)
def retry_notifications(event: scheduler_fn.ScheduledEvent) -> None:
    """Recover bounded recent sources and retry already-persisted sends."""
    db = firestore.client()
    _reconcile_notifications(db)
    for state in ("pending", "sending"):
        for snapshot in db.collection("notificationEvents").where("state", "==", state).limit(500).stream():
            try:
                _deliver_notification(snapshot.reference)
            except Exception:
                logging.exception("Notification retry failed")


@firestore_fn.on_document_created(document="courses/{courseId}/groups/{groupId}/messages/{messageId}", region=REGION)
def notify_group_message(event: firestore_fn.Event[firestore_fn.DocumentSnapshot | None]) -> None:
    if event.data:
        _notify_snapshot(event.data, "message")


@firestore_fn.on_document_created(document="courses/{courseId}/groups/{groupId}/studySessions/{sessionId}", region=REGION)
def notify_new_session(event: firestore_fn.Event[firestore_fn.DocumentSnapshot | None]) -> None:
    if event.data:
        _notify_snapshot(event.data, "session")


@firestore_fn.on_document_updated(document="courses/{courseId}/groups/{groupId}/studySessions/{sessionId}", region=REGION)
def notify_session_revision(event: firestore_fn.Event[firestore_fn.Change[firestore_fn.DocumentSnapshot] | None]) -> None:
    if not event.data:
        return
    before, after = event.data.before.to_dict(), event.data.after.to_dict()
    if before.get("start") != after.get("start") or before.get("end") != after.get("end"):
        _notify_snapshot(event.data.after, "revision")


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
