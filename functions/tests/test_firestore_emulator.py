"""Transactions against a real Firestore emulator, never the live project.

Run with: firebase emulators:exec --only firestore --project demo-focusnflow
  "/tmp/focusnflow-venv/bin/pytest -q functions/tests/test_firestore_emulator.py"
"""
import os
from concurrent.futures import ThreadPoolExecutor
from inspect import unwrap
from types import SimpleNamespace
from threading import Barrier
from uuid import uuid4

import pytest
from firebase_functions import https_fn
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore

import main


pytestmark = pytest.mark.skipif(
    not os.environ.get("FIRESTORE_EMULATOR_HOST") or
    os.environ.get("GCLOUD_PROJECT") != "demo-focusnflow",
    reason="Only run against the demo Firestore emulator",
)


def request(uid, action, course_id, group_id):
    return SimpleNamespace(
        auth=SimpleNamespace(uid=uid, token={"email": f"{uid}@example.edu", "email_verified": True}),
        data={"action": action, "courseId": course_id, "groupId": group_id},
    )


@pytest.fixture
def group(monkeypatch):
    # The emulator accepts anonymous transport credentials; never load a live
    # service account or application-default credential for this test.
    db = firestore.Client(project="demo-focusnflow", credentials=AnonymousCredentials())
    monkeypatch.setattr(main.firestore, "client", lambda: db)
    course_id = f"test-{uuid4().hex}"
    group_id = "group"
    owner = f"owner-{uuid4().hex}"
    members = [f"member-{uuid4().hex}" for _ in range(2)]
    db.collection("courses").document(course_id).set({"code": course_id})
    ref = db.collection("courses").document(course_id).collection("groups").document(group_id)
    ref.set({"name": "Emulator group", "ownerId": owner, "memberIds": [owner], "maxSize": 2})
    for uid in [owner, *members]:
        db.collection("users").document(uid).set({"enrolledCourseIds": [course_id]})
    yield db, course_id, group_id, owner, members, ref
    db.recursive_delete(db.collection("courses").document(course_id))
    for uid in [owner, *members]:
        db.recursive_delete(db.collection("users").document(uid))


def test_concurrent_join_never_exceeds_capacity(group):
    """Two callers race for one seat: at most one wins and capacity never breaks.

    `main._run_transaction` deliberately reports an exhausted Firestore retry as
    ABORTED ("Concurrent change. Please try again."), so a round in which *both*
    callers abort is a designed outcome under contention rather than a capacity
    failure. Asserting that exactly one caller wins on the first round therefore
    asserts something the server never promised, and it failed about once in ten
    runs. Retry the race instead, so the test still proves a seat can be taken,
    and check the invariant that actually matters after every round.
    """
    _, course, group_id, owner, members, ref = group
    # Contention and a genuinely full group are the only acceptable refusals.
    # Anything else (permission, not-found, internal) is a real defect.
    tolerated = {https_fn.FunctionsErrorCode.ABORTED,
                 https_fn.FunctionsErrorCode.FAILED_PRECONDITION}
    winners = 0
    aborted_rounds = 0

    for _ in range(6):
        ready = Barrier(2)
        codes = []

        def join(uid):
            ready.wait(timeout=10)
            try:
                return unwrap(main.campus_action)(request(uid, "join", course, group_id))
            except https_fn.HttpsError as exc:
                codes.append(exc.code)
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(join, members))

        unexpected = [code for code in codes if code not in tolerated]
        assert not unexpected, f"unexpected refusal codes: {unexpected}"

        round_winners = sum(result is not None for result in results)
        assert round_winners <= 1, "two callers took the same single seat"
        winners += round_winners

        # The seat count must match the number of accepted joins exactly: this
        # catches both an over-capacity write and a write with no winner.
        state = ref.get().to_dict()
        assert state["ownerId"] == owner
        assert len(state["memberIds"]) == 1 + winners
        assert len(state["memberIds"]) <= int(state["maxSize"])

        if winners:
            break
        aborted_rounds += 1

    assert winners == 1, f"no caller ever joined; {aborted_rounds} rounds all aborted"
    final = ref.get().to_dict()
    assert len(final["memberIds"]) == int(final["maxSize"]) == 2


def test_owner_deletion_cleans_children_and_blocks_non_owner(group):
    _, course, group_id, owner, members, ref = group
    ref.update({"memberIds": [owner, members[0]]})
    ref.collection("messages").document("one").set({"text": "emulator data"})
    ref.collection("studySessions").document("one").set({"title": "emulator data"})

    with pytest.raises(https_fn.HttpsError):
        unwrap(main.campus_action)(request(members[0], "delete_group", course, group_id))
    assert ref.get().exists

    assert unwrap(main.campus_action)(request(owner, "delete_group", course, group_id)) == {"deleted": True}
    assert not ref.get().exists
    assert not list(ref.collection("messages").stream())
    assert not list(ref.collection("studySessions").stream())
    tombstone = ref.parent.parent.collection("deletedGroups").document(group_id)
    assert tombstone.get().exists


def test_interrupted_deletion_blocks_join_then_owner_retry_completes(group, monkeypatch):
    db, course, group_id, owner, members, ref = group
    ref.collection("messages").document("one").set({"text": "emulator data"})
    original_delete = db.recursive_delete

    def interrupted(_collection):
        raise RuntimeError("simulated cleanup interruption")

    monkeypatch.setattr(db, "recursive_delete", interrupted)
    with pytest.raises(RuntimeError, match="interruption"):
        unwrap(main.campus_action)(request(owner, "delete_group", course, group_id))
    monkeypatch.setattr(db, "recursive_delete", original_delete)

    assert ref.get().to_dict()["deleting"] is True
    with pytest.raises(https_fn.HttpsError):
        unwrap(main.campus_action)(request(members[0], "join", course, group_id))
    assert unwrap(main.campus_action)(request(owner, "delete_group", course, group_id)) == {"deleted": True}
    assert not ref.get().exists
    assert not list(ref.collection("messages").stream())


def test_concurrent_check_in_never_exceeds_capacity(group):
    db, _, _, _, members, _ = group
    room = db.collection("rooms").document(f"race-{uuid4().hex}")
    room.set({"capacity": 1, "occupancy": 0, "lastReportAt": None})
    ready = Barrier(2)

    def check_in(uid):
        req = SimpleNamespace(
            auth=SimpleNamespace(uid=uid, token={"email": f"{uid}@example.edu", "email_verified": True}),
            data={"action": "check_in", "roomId": room.id},
        )
        ready.wait(timeout=10)
        try:
            return unwrap(main.campus_action)(req)
        except https_fn.HttpsError as error:
            return error

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(check_in, members))
        assert sum(isinstance(result, dict) for result in results) == 1
        failures = [result for result in results if isinstance(result, https_fn.HttpsError)]
        assert len(failures) == 1
        assert failures[0].code in (main.Err.FAILED_PRECONDITION, main.Err.ABORTED)
        assert room.get().to_dict()["occupancy"] == 1
        assert len(list(room.collection("checkins").stream())) == 1
    finally:
        db.recursive_delete(room)


def test_notification_reconciliation_recovers_interrupted_trigger(group, monkeypatch):
    """Use real Firestore source/query/marker paths, without sending FCM."""
    import hashlib
    from datetime import datetime, timezone
    db, course, group_id, owner, _, group_ref = group
    message = group_ref.collection('messages').document('recovery')
    message.set({'senderId': owner, 'sentAt': datetime.now(timezone.utc), 'text': 'disposable'})
    snapshot = message.get()
    key = main._notification_key('message', message.path)
    marker = db.collection('notificationEvents').document(hashlib.sha256(key.encode()).hexdigest())
    original = main._notify_group
    attempts = []
    def interrupted(*args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError('interrupted before queue creation')
        return original(*args, **kwargs)
    monkeypatch.setattr(main, '_notify_group', interrupted)
    monkeypatch.setattr(main, '_deliver_notification', lambda ref: None)
    try:
        with pytest.raises(RuntimeError, match='before queue'):
            main._notify_snapshot(snapshot, 'message')
        assert not marker.get().exists
        main._reconcile_notifications(db)
        assert marker.get().exists
        assert marker.get().to_dict()['state'] == 'pending'
        main._notify_snapshot(snapshot, 'message')
        main._reconcile_notifications(db)
        assert marker.get().exists
        assert marker.get().to_dict()['attempts'] == 0
    finally:
        marker.delete()
