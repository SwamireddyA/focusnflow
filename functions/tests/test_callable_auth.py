from types import SimpleNamespace
import pytest


def test_flutter_callable_integer_decoding_rejects_malformed_values():
    import main
    assert main._callable_int({'@type': 'type.googleapis.com/google.protobuf.Int64Value', 'value': '-300'}) == -300
    assert main._callable_int(1500) == 1500
    for value in (True, {'@type': 'other', 'value': '1'}, {'value': '1'}, '2.5'):
        with pytest.raises(ValueError):
            main._callable_int(value)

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


def test_notification_event_is_persisted_before_delivery_and_redelivery_reuses_it(monkeypatch):
    from google.api_core.exceptions import AlreadyExists

    class Marker:
        value = None
        def create(self, value):
            if self.value is not None:
                raise AlreadyExists('event already queued')
            self.value = value
    marker = Marker()
    class DB:
        def collection(self, name):
            if name == 'notificationEvents':
                return SimpleNamespace(document=lambda _: marker)
            if name == 'courses':
                return SimpleNamespace(document=lambda _: SimpleNamespace(collection=lambda _: SimpleNamespace(
                    document=lambda _: SimpleNamespace(get=lambda: SimpleNamespace(exists=True,
                        to_dict=lambda: {'memberIds': ['sender', 'recipient']})))))
            if name == 'users':
                return SimpleNamespace(document=lambda _: SimpleNamespace(get=lambda: SimpleNamespace(
                    to_dict=lambda: {'fcmTokens': ['token']})))
            raise AssertionError(name)
    monkeypatch.setattr(main.firestore, 'client', lambda: DB())
    delivered = []
    monkeypatch.setattr(main, '_deliver_notification', lambda ref: delivered.append(ref.value))
    event = SimpleNamespace(id='event-id', params={'courseId': 'C', 'groupId': 'G'})
    main._notify_group(event, 'sender', 'title', 'body')
    main._notify_group(event, 'sender', 'title', 'body')
    assert marker.value['state'] == 'pending'
    assert marker.value['tokens'] == ['token']
    assert len(delivered) == 2  # A duplicate trigger can recover an existing queue.
