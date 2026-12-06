from notification_logic import retry_delay_seconds
from types import SimpleNamespace
from datetime import datetime, timezone

from firebase_admin import messaging
import main


def test_retry_backoff_is_bounded():
    assert [retry_delay_seconds(n) for n in (1, 2, 3, 4, 8, 100)] == [30, 60, 120, 240, 3600, 3600]


def test_partial_fcm_failure_only_retries_failed_token(monkeypatch):
    class Ref:
        id = 'event'
        value = {'state': 'pending', 'attempts': 0, 'tokens': ['ok', 'retry'],
                 'tokenOwners': {'ok': 'member', 'retry': 'member'},
                 'courseId': 'c', 'groupId': 'g', 'title': 'Study', 'body': 'Reminder'}
        def get(self, transaction=None):
            return SimpleNamespace(exists=True, to_dict=lambda: dict(self.value))
        def update(self, values):
            self.value.update(values)
    ref = Ref()

    class DB:
        def transaction(self):
            return SimpleNamespace(update=lambda ref, data: ref.update(data))
        def collection(self, name):
            if name == 'courses':
                group = SimpleNamespace(get=lambda: SimpleNamespace(exists=True,
                    to_dict=lambda: {'memberIds': ['member']}))
                return SimpleNamespace(document=lambda _: SimpleNamespace(collection=lambda _:
                    SimpleNamespace(document=lambda _: group)))
            if name == 'accountDeletions':
                return SimpleNamespace(document=lambda _: SimpleNamespace(get=lambda: SimpleNamespace(exists=False)))
            if name == 'users':
                return SimpleNamespace(document=lambda _: SimpleNamespace(get=lambda: SimpleNamespace(
                    to_dict=lambda: {'fcmTokens': ['ok', 'retry']})))
            raise AssertionError(name)
    monkeypatch.setattr(main.firestore, 'client', lambda: DB())
    monkeypatch.setattr(main.firestore, 'transactional', lambda fn: fn)
    monkeypatch.setattr(messaging, 'send_each_for_multicast', lambda message: SimpleNamespace(responses=[
        SimpleNamespace(success=True), SimpleNamespace(success=False, exception=RuntimeError('temporary')),
    ]))
    main._deliver_notification(ref, datetime.now(timezone.utc))
    assert ref.value['state'] == 'pending'
    assert ref.value['tokens'] == ['retry']
    assert ref.value['attempts'] == 1
