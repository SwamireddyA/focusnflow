"""Cleanup behavior using fake Firestore; emulator and live tests are still required."""
from types import SimpleNamespace
import pytest

import account_deletion


class Snapshot:
    def __init__(self, value=None):
        self.value = value
        self.exists = value is not None

    def to_dict(self):
        return self.value


class EmptyCollection:
    def where(self, *args):
        return self

    def stream(self):
        return iter(())

    def document(self, name):
        return SimpleNamespace(get=lambda: Snapshot())


class Group:
    def __init__(self, members, owner):
        self.data = {"memberIds": members, "ownerId": owner}
        self.id = "g1"
        self.parent = SimpleNamespace(parent=SimpleNamespace(collection=lambda _: EmptyCollection()))
        self.deleted = False

    def collection(self, name):
        return EmptyCollection()

    def get(self, transaction=None):
        return Snapshot(None if self.deleted else self.data)

    def collections(self):
        return []

    def delete(self):
        self.deleted = True


class Transaction:
    def __init__(self, group):
        self.group = group

    def update(self, ref, changes):
        ref.data.update(changes)

    def set(self, ref, data):
        pass


class Database:
    def __init__(self, group):
        self.group = group

    def transaction(self):
        return Transaction(self.group)

    def recursive_delete(self, ref):
        pass


def test_deletion_transfers_owner_and_removes_member(monkeypatch):
    monkeypatch.setattr(account_deletion.firestore, "transactional", lambda fn: fn)
    group = Group(["leaving", "remaining"], "leaving")
    account_deletion._remove_group_data(Database(group), group, "leaving")
    assert group.data == {"memberIds": ["remaining"], "ownerId": "remaining"}
    assert not group.deleted
    # The cleanup may run again after a worker interruption.
    account_deletion._remove_group_data(Database(group), group, "leaving")
    assert group.data["ownerId"] == "remaining"


def test_deletion_removes_final_members_group(monkeypatch):
    monkeypatch.setattr(account_deletion.firestore, "transactional", lambda fn: fn)
    group = Group(["leaving"], "leaving")
    account_deletion._remove_group_data(Database(group), group, "leaving")
    assert group.deleted


def test_auth_identity_is_preserved_when_storage_cleanup_fails(monkeypatch):
    class Document:
        def collection(self, name):
            return EmptyCollection()
        def delete(self):
            pass
    class DB:
        def collection(self, name):
            return SimpleNamespace(document=lambda _: Document())
        def collection_group(self, name):
            return EmptyCollection()
    monkeypatch.setattr(account_deletion.storage, 'bucket', lambda **_: (_ for _ in ()).throw(
        PermissionError('Storage permission unavailable')))
    called = []
    monkeypatch.setattr(account_deletion.auth, 'delete_user', lambda uid: called.append(uid))
    # Active-room lookup and collection-group scans have no records.
    monkeypatch.setattr(EmptyCollection, 'document', lambda self, name: Document())
    with pytest.raises(PermissionError):
        account_deletion.purge_account(DB(), 'student')
    assert called == []
