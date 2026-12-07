"""Cross-service smoke test; requires the isolated demo Firebase emulators.

Run through `firebase emulators:exec --project demo-focusnflow` with Auth,
Firestore, Functions and Storage. Never point this test at a live project.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import pytest
from firebase_admin import auth, get_app, initialize_app
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore


PROJECT = "demo-focusnflow"
pytestmark = pytest.mark.skipif(
    os.getenv("GCLOUD_PROJECT") != PROJECT
    or not os.getenv("FIREBASE_AUTH_EMULATOR_HOST")
    or not os.getenv("FIRESTORE_EMULATOR_HOST")
    or not os.getenv("FIREBASE_STORAGE_EMULATOR_HOST")
    or not os.getenv("FIREBASE_EMULATOR_HUB"),
    reason="Only runs with the isolated demo Firebase emulators",
)


def post(url, body, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, data=json.dumps(body).encode(), headers=headers)
    try:
        with urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def callable_action(name, data, token):
    return post(f"http://127.0.0.1:5001/{PROJECT}/us-east1/{name}",
                {"data": data}, token)


def signed_in_user():
    password = uuid4().hex + "Aa1!"
    email = f"test-{uuid4().hex}@example.edu"
    user = auth.create_user(email=email, password=password, email_verified=True)
    status, result = post(
        "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=demo",
        {"email": email, "password": password, "returnSecureToken": True},
    )
    assert status == 200
    return user.uid, result["idToken"]


@pytest.fixture
def demo():
    try:
        get_app()
    except ValueError:
        initialize_app(options={"projectId": PROJECT})
    db = firestore.Client(project=PROJECT, credentials=AnonymousCredentials())
    first, first_token = signed_in_user()
    second, second_token = signed_in_user()
    outsider, outsider_token = signed_in_user()
    course = f"demo-{uuid4().hex}"
    group_id = "study-group"
    room_id = f"room-{uuid4().hex}"
    course_ref = db.collection("courses").document(course)
    group = course_ref.collection("groups").document(group_id)
    room = db.collection("rooms").document(room_id)
    course_ref.set({"code": course})
    group.set({"name": "Demo group", "ownerId": first,
               "memberIds": [first], "maxSize": 2})
    room.set({"name": "Illustrative room", "building": "Demo only",
              "capacity": 1, "occupancy": 0, "amenities": [], "lastReportAt": None})
    for uid in (first, second):
        db.collection("users").document(uid).set({"enrolledCourseIds": [course]})
    yield (db, course, group_id, room_id, group,
           (first, first_token), (second, second_token), (outsider, outsider_token))
    db.recursive_delete(course_ref)
    db.recursive_delete(room)
    for uid in (first, second, outsider):
        db.recursive_delete(db.collection("users").document(uid))
        try:
            auth.delete_user(uid)
        except auth.UserNotFoundError:
            pass


def test_callables_capacity_timer_and_two_firestore_triggers(demo):
    db, course, group_id, room_id, group, first, second, outsider = demo
    first_uid, first_token = first
    second_uid, second_token = second
    _, outsider_token = outsider

    status, _ = callable_action("server_clock", {}, first_token)
    assert status == 200
    # Flutter's callable codec wraps Dart ints as protobuf Int64Value JSON.
    monday = datetime.now(timezone.utc).date()
    monday -= timedelta(days=monday.weekday())
    status, plan = callable_action("generate_plan", {
        "weekStart": monday.isoformat(),
        "tzOffsetMinutes": {"@type": "type.googleapis.com/google.protobuf.Int64Value", "value": "330"},
        "mode": "optimizer",
    }, first_token)
    assert status == 200, plan
    assert plan["result"]["weekId"] == monday.isoformat()
    status, _ = callable_action("campus_action", {"action": "check_in", "roomId": room_id}, first_token)
    assert status == 200
    status, _ = callable_action("campus_action", {"action": "check_in", "roomId": room_id}, second_token)
    assert status == 400  # room full; server rejects a second occupant
    assert db.collection("rooms").document(room_id).get().to_dict()["occupancy"] == 1
    status, _ = callable_action("campus_action", {"action": "check_out", "roomId": room_id}, first_token)
    assert status == 200

    status, _ = callable_action("campus_action", {"action": "join", "courseId": course,
                                                    "groupId": group_id}, second_token)
    assert status == 200
    assert group.get().to_dict()["memberIds"] == [first_uid, second_uid]
    timer = {"courseId": course, "groupId": group_id, "action": "start",
             "requestId": uuid4().hex,
             "durationSec": {"@type": "type.googleapis.com/google.protobuf.Int64Value", "value": "1500"}}
    status, started = callable_action("timer_action", timer, second_token)
    assert status == 200
    status, repeated = callable_action("timer_action", timer, second_token)
    assert status == 200 and repeated["result"]["version"] == started["result"]["version"]
    status, _ = callable_action("timer_action", timer, outsider_token)
    assert status == 403

    group.collection("messages").document("first-message").set({
        "text": "Emulator message", "senderId": first_uid,
        "sentAt": firestore.SERVER_TIMESTAMP,
    })
    start = datetime.now(timezone.utc) + timedelta(days=1)
    status, result = callable_action("campus_action", {
        "action": "propose_session", "courseId": course, "groupId": group_id,
        "title": "Demo session", "start": start.isoformat(),
        "end": (start + timedelta(hours=1)).isoformat(),
    }, first_token)
    assert status == 200, result
    session_id = result["result"]["sessionId"]

    status, _ = callable_action("campus_action", {
        "action": "respond_session", "courseId": course, "groupId": group_id,
        "sessionId": session_id, "accept": True,
    }, second_token)
    assert status == 200
    other_group_id = "overlap-group"
    db.collection("courses").document(course).collection("groups").document(other_group_id).set({
        "name": "Other group", "ownerId": second_uid,
        "memberIds": [second_uid], "maxSize": 2,
    })
    status, _ = callable_action("campus_action", {
        "action": "propose_session", "courseId": course, "groupId": other_group_id,
        "start": start.isoformat(), "end": (start + timedelta(hours=1)).isoformat(),
    }, second_token)
    assert status == 400  # accepted session blocks an overlapping proposal
    status, _ = callable_action("campus_action", {
        "action": "revise_session", "courseId": course, "groupId": group_id,
        "sessionId": session_id, "start": (start + timedelta(hours=2)).isoformat(),
        "end": (start + timedelta(hours=3)).isoformat(),
    }, first_token)
    assert status == 200
    revised = group.collection("studySessions").document(session_id).get().to_dict()
    assert revised["acceptedBy"] == [first_uid] and len(revised["history"]) == 1

    # Firestore's Eventarc bridge is asynchronous. Three trigger types create
    # distinct queue records and complete without contacting FCM (no tokens).
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        events = [d.to_dict() for d in db.collection("notificationEvents").stream()]
        titles = {event.get("title") for event in events if event.get("state") == "done"}
        if {"New group message", "New study session", "Study session changed"} <= titles:
            break
        time.sleep(0.25)
    assert {"New group message", "New study session", "Study session changed"} <= titles


def test_account_deletion_transfers_owner_and_cleans_private_data(demo):
    db, course, group_id, room_id, group, first, second, _ = demo
    uid, token = first
    other_uid, _ = second
    user = db.collection("users").document(uid)
    group.update({"memberIds": [uid, other_uid]})
    group.collection("messages").document("mine").set({"senderId": uid, "text": "Remove me"})
    user.collection("tasks").document("mine").set({"title": "Private"})
    db.collection("publicProfiles").document(uid).set({"displayName": "Demo"})

    status, result = callable_action("delete_account", {}, token)
    assert status == 200, result
    assert result["result"]["cleanupPending"] is False
    assert not user.get().exists
    assert not db.collection("publicProfiles").document(uid).get().exists
    assert group.get().to_dict()["ownerId"] == other_uid
    assert group.get().to_dict()["memberIds"] == [other_uid]
    assert not group.collection("messages").document("mine").get().exists
    assert db.collection("accountDeletions").document(uid).get().to_dict()["state"] == "done"
    with pytest.raises(auth.UserNotFoundError):
        auth.get_user(uid)


def test_group_deletion_denies_nonowner_and_removes_children(demo):
    db, course, group_id, _, group, first, second, _ = demo
    _, owner_token = first
    _, other_token = second
    group.collection("messages").document("old").set({"text": "Disposable"})
    group.collection("studySessions").document("old").set({"title": "Disposable"})
    command = {"action": "delete_group", "courseId": course, "groupId": group_id}
    status, _ = callable_action("campus_action", command, other_token)
    assert status == 403 and group.get().exists
    status, result = callable_action("campus_action", command, owner_token)
    assert status == 200, result
    assert result["result"]["deleted"] is True
    assert not group.get().exists
    assert not group.collection("messages").document("old").get().exists
    assert not group.collection("studySessions").document("old").get().exists
    tombstone = db.collection("courses").document(course).collection("deletedGroups").document(group_id)
    assert tombstone.get().exists
