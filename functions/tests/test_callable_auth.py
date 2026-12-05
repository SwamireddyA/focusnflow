from types import SimpleNamespace

import pytest
from firebase_functions import https_fn
from main import _uid
import main


def test_callable_requires_verified_campus_email():
    for auth in (None,
                 SimpleNamespace(uid="x", token={"email": "person@school.edu", "email_verified": False}),
                 SimpleNamespace(uid="x", token={"email": "person@example.com", "email_verified": True})):
        with pytest.raises(https_fn.HttpsError):
            _uid(SimpleNamespace(auth=auth))
    assert _uid(SimpleNamespace(auth=SimpleNamespace(
        uid="valid", token={"email": "PERSON@SCHOOL.EDU", "email_verified": True}))) == "valid"


def test_notification_failure_releases_marker_for_retry(monkeypatch):
    class Marker:
        deleted = False
        def create(self, _): pass
        def delete(self): self.deleted = True
    marker = Marker()
    class DB:
        def collection(self, name):
            if name == 'notificationEvents':
                return SimpleNamespace(document=lambda _: marker)
            raise RuntimeError('temporary database failure')
    monkeypatch.setattr(main.firestore, 'client', lambda: DB())
    event = SimpleNamespace(id='event-id', params={'courseId': 'C', 'groupId': 'G'})
    with pytest.raises(RuntimeError):
        main._notify_group(event, 'sender', 'title', 'body')
    assert marker.deleted
