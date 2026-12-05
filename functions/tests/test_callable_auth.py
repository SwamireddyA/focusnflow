from types import SimpleNamespace

import pytest
from firebase_functions import https_fn
from main import _uid


def test_callable_requires_verified_campus_email():
    for auth in (None,
                 SimpleNamespace(uid="x", token={"email": "person@school.edu", "email_verified": False}),
                 SimpleNamespace(uid="x", token={"email": "person@example.com", "email_verified": True})):
        with pytest.raises(https_fn.HttpsError):
            _uid(SimpleNamespace(auth=auth))
    assert _uid(SimpleNamespace(auth=SimpleNamespace(
        uid="valid", token={"email": "PERSON@SCHOOL.EDU", "email_verified": True}))) == "valid"
