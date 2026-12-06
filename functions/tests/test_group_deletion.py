"""Unit-level deletion recovery checks; not a substitute for emulator concurrency tests."""
from types import SimpleNamespace
from inspect import unwrap

import pytest
from firebase_functions import https_fn

import main


class FakeSnapshot:
    def __init__(self, value):
        self.value = value
        self.exists = value is not None

    def to_dict(self):
        return dict(self.value) if self.value is not None else None


class FakeDocument:
    def __init__(self, db, path):
        self.db, self.path = db, path

    def collection(self, name):
        return FakeCollection(self.db, self.path + "/" + name)

    def get(self, transaction=None):
        return FakeSnapshot(self.db.documents.get(self.path))

    def collections(self):
        return [FakeCollection(self.db, self.path + "/messages")]

    def delete(self):
        self.db.documents.pop(self.path, None)


class FakeCollection:
    def __init__(self, db, path):
        self.db, self.path = db, path

    def document(self, name):
        return FakeDocument(self.db, self.path + "/" + name)


class FakeDB:
    group_path = "courses/C/groups/G"

    def __init__(self):
        self.documents = {self.group_path: {"ownerId": "owner", "memberIds": ["owner", "member"]}}
        self.children = {"message"}
        self.fail_cleanup = False

    def collection(self, name):
        return FakeCollection(self, name)

    def transaction(self):
        return self

    def update(self, ref, data):
        self.documents[ref.path].update(data)

    def set(self, ref, data):
        self.documents[ref.path] = dict(data)

    def recursive_delete(self, collection):
        if self.fail_cleanup:
            raise RuntimeError("temporary cleanup failure")
        self.children.clear()


def request(uid, action="delete_group"):
    return SimpleNamespace(auth=SimpleNamespace(uid=uid, token={"email": "x@school.edu", "email_verified": True}),
                           data={"action": action, "courseId": "C", "groupId": "G"})


@pytest.fixture
def fake_db(monkeypatch):
    db = FakeDB()
    monkeypatch.setattr(main.firestore, "client", lambda: db)
    monkeypatch.setattr(main.firestore, "transactional", lambda f: f)
    return db


def test_non_owner_cannot_delete(fake_db):
    with pytest.raises(https_fn.HttpsError):
        unwrap(main.campus_action)(request("member"))
    assert not fake_db.documents[fake_db.group_path].get("deleting", False)
    assert fake_db.children == {"message"}


def test_interrupted_delete_keeps_marker_and_owner_can_retry(fake_db):
    fake_db.fail_cleanup = True
    with pytest.raises(RuntimeError):
        unwrap(main.campus_action)(request("owner"))
    assert fake_db.documents[fake_db.group_path]["deleting"] is True
    assert "courses/C/deletedGroups/G" in fake_db.documents
    with pytest.raises(https_fn.HttpsError):
        unwrap(main.campus_action)(request("member", "join"))
    fake_db.fail_cleanup = False
    assert unwrap(main.campus_action)(request("owner")) == {"deleted": True}
    assert fake_db.group_path not in fake_db.documents
    assert not fake_db.children
