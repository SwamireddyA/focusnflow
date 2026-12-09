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


def test_interrupted_trigger_is_recovered_once_by_reconciliation(monkeypatch):
    """A source record survives a trigger error before any queue write."""
    from datetime import timedelta
    now = main.NOTIFICATION_RECONCILE_START + timedelta(hours=1)
    ref = SimpleNamespace(path='courses/c/groups/g/messages/m')
    snapshot = SimpleNamespace(reference=ref, to_dict=lambda: {
        'sentAt': now, 'senderId': 'sender', 'text': 'synthetic',
    })
    queued = {}
    calls = []
    def queue(event, sender, title, body, notification_key=None):
        calls.append(notification_key)
        if len(calls) == 1:
            raise RuntimeError('injected pre-queue interruption')
        queued.setdefault(notification_key, (sender, title))
    monkeypatch.setattr(main, '_notify_group', queue)
    import pytest
    with pytest.raises(RuntimeError, match='pre-queue'):
        main._notify_snapshot(snapshot, 'message')
    assert not queued
    main._notify_snapshot(snapshot, 'message')  # subsequent reconciliation
    main._notify_snapshot(snapshot, 'message')  # duplicate trigger or scan
    assert len(queued) == 1
    assert len(set(calls)) == 1


def test_reconciliation_skips_deleted_old_invalid_and_unversioned_records(monkeypatch):
    from datetime import timedelta
    calls = []
    monkeypatch.setattr(main, '_notify_group', lambda *args, **kwargs: calls.append(kwargs))
    now = main.NOTIFICATION_RECONCILE_START + timedelta(hours=1)
    def snap(path, data):
        return SimpleNamespace(reference=SimpleNamespace(path=path), to_dict=lambda: data)
    main._notify_snapshot(snap('courses/c/groups/g/messages/m', {'sentAt': now, 'deleted': True}), 'message')
    main._notify_snapshot(snap('courses/c/groups/g/messages/m', {'sentAt': now - timedelta(days=2)}), 'message')
    main._notify_snapshot(snap('unrelated/a/messages/m', {'sentAt': now}), 'message')
    main._notify_snapshot(snap('courses/c/groups/g/studySessions/s', {'updatedAt': now}), 'revision')
    assert not calls


def test_distinct_session_revisions_have_distinct_stable_keys():
    from datetime import timedelta
    now = main.NOTIFICATION_RECONCILE_START + timedelta(hours=1)
    path = 'courses/c/groups/g/studySessions/s'
    assert main._notification_key('revision', path, now) == main._notification_key('revision', path, now)
    assert main._notification_key('revision', path, now) != main._notification_key('revision', path, now + timedelta(seconds=1))
    assert main._notification_key('revision', path, None) is None


def test_recovery_queries_are_bounded_and_isolate_per_record_failure(monkeypatch):
    from datetime import timedelta
    now = main.NOTIFICATION_RECONCILE_START + timedelta(hours=1)
    seen = []
    class Query:
        def __init__(self, collection): self.collection = collection
        def where(self, **kwargs): return self
        def order_by(self, field, direction):
            assert direction == 'DESCENDING'
            self.field = field
            return self
        def limit(self, value):
            assert value == main.NOTIFICATION_SCAN_LIMIT
            return self
        def stream(self): return [self.field, self.field + '-second']
    class DB:
        def collection_group(self, collection): return Query(collection)
    def observe(item, kind):
        seen.append((item, kind))
        if not item.endswith('-second'): raise RuntimeError('one bad record')
    monkeypatch.setattr(main, '_notify_snapshot', observe)
    main._reconcile_notifications(DB(), now)
    assert len(seen) == 6
    assert {kind for _, kind in seen} == {'message', 'session', 'revision'}


def test_delivery_filters_removed_members_and_clears_stale_token(monkeypatch):
    sent = []
    cleaned = []
    class Ref:
        value = {'state': 'pending', 'attempts': 0, 'tokens': ['stale', 'removed'],
                 'tokenOwners': {'stale': 'member', 'removed': 'exmember'},
                 'courseId': 'c', 'groupId': 'g', 'title': 'Study', 'body': 'Reminder'}
        def get(self, transaction=None):
            return SimpleNamespace(exists=True, to_dict=lambda: dict(self.value))
        def update(self, values): self.value.update(values)
    class DB:
        def transaction(self): return SimpleNamespace(update=lambda ref, data: ref.update(data))
        def collection(self, name):
            if name == 'courses':
                group = SimpleNamespace(get=lambda: SimpleNamespace(exists=True,
                    to_dict=lambda: {'memberIds': ['member']}))
                return SimpleNamespace(document=lambda _: SimpleNamespace(collection=lambda _:
                    SimpleNamespace(document=lambda _: group)))
            if name == 'accountDeletions':
                return SimpleNamespace(document=lambda _: SimpleNamespace(get=lambda: SimpleNamespace(exists=False)))
            if name == 'users':
                return SimpleNamespace(document=lambda _: SimpleNamespace(
                    get=lambda: SimpleNamespace(to_dict=lambda: {'fcmTokens': ['stale']}),
                    update=lambda values: cleaned.append(values)))
            raise AssertionError(name)
    def send(message):
        sent.extend(message.tokens)
        return SimpleNamespace(responses=[SimpleNamespace(success=False,
            exception=messaging.UnregisteredError('stale'))])
    monkeypatch.setattr(main.firestore, 'client', lambda: DB())
    monkeypatch.setattr(main.firestore, 'transactional', lambda fn: fn)
    monkeypatch.setattr(messaging, 'send_each_for_multicast', send)
    ref = Ref()
    main._deliver_notification(ref, datetime.now(timezone.utc))
    assert sent == ['stale']
    assert len(cleaned) == 1
    assert ref.value['state'] == 'done'
    assert ref.value['tokens'] == []


def test_reconcile_start_defaults_when_unset(monkeypatch):
    monkeypatch.delenv('FNF_RECONCILE_START', raising=False)
    assert main._reconcile_start() == main._RECONCILE_START_DEFAULT


def test_reconcile_start_reads_the_environment(monkeypatch):
    monkeypatch.setenv('FNF_RECONCILE_START', '2026-12-20T18:30:00Z')
    assert main._reconcile_start() == datetime(2026, 12, 20, 18, 30, tzinfo=timezone.utc)


def test_reconcile_start_accepts_a_later_rollout_timestamp():
    later = '2026-12-20T18:30:00Z'
    assert main._reconcile_start(later) == datetime(2026, 12, 20, 18, 30, tzinfo=timezone.utc)


def test_reconcile_start_never_moves_earlier_than_the_v2_rollout():
    """An earlier floor would let the old event-id markers replay."""
    assert main._reconcile_start('2026-11-01T00:00:00Z') == main._RECONCILE_START_DEFAULT


def test_reconcile_start_rejects_unusable_values():
    for raw in ('not-a-date', '2026-12-20T18:30:00', '', '   '):
        assert main._reconcile_start(raw) == main._RECONCILE_START_DEFAULT
