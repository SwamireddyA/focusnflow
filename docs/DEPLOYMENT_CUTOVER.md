# Notification deployment cutover

Owner: Gowtham Revanur (GR-03 Firebase/reliability). This is a procedure and a risk statement, not a record of a completed deployment. Nothing in this repository has been deployed to Cloud Functions: the project is on the Spark plan and the owner declined a paid Blaze upgrade, so Functions and Storage were never live. **At the time of writing the replay window described below is empty**, because there has never been live notification traffic. Follow this document if that ever changes.

## The risk

Notification sends are persisted before they are delivered, so a scheduled worker can recover them. Each queued send is one document in `notificationEvents`, whose id is a SHA-256 digest of a key. That key changed:

| Version | Key used for the queue marker |
| --- | --- |
| Before 2026-12-09 | the raw Firestore trigger event id (`event.id`) |
| 2026-12-09 onward | a deterministic key, `v2:{kind}:{document path}:{version}` |

The deterministic key is what lets a trigger and the scheduled reconciliation agree on the same marker for the same source record, which is how a trigger that dies before writing its marker gets recovered.

The two key spaces never collide. That is deliberate, and it is also the hazard: **a record that the old code had already notified carries an old-style marker, which the new code cannot see.** If reconciliation is allowed to scan such a record, it finds no marker, creates a `v2:` one, and sends the notification a second time.

Reconciliation only looks at records newer than a floor, so the exposure is bounded to:

> every message, new session and session revision written **after the floor but before the rollout**.

With a floor hardcoded in the past and a 24-hour lookback, a deployment would re-notify up to 24 hours of already-notified traffic, capped at 200 records per event type per run.

## The control

`functions/main.py` resolves the floor through `_reconcile_start()`:

* `FNF_RECONCILE_START` (RFC 3339, UTC) overrides the floor. Set it to the rollout timestamp so no pre-rollout record is ever scanned.
* Unset, unparsable, or missing a UTC offset falls back to the build-time default rather than widening the window. A bad value cannot silently disable the guard.
* The floor is clamped with `max()` so it can never move **earlier** than `2026-12-09`, the first rollout of the `v2:` scheme. An earlier floor would reintroduce exactly the replay this prevents.

Unit tests in `functions/tests/test_notification_logic.py` cover the default, the environment override, the clamp against an earlier value, and rejection of unusable input.

## Procedure for the first real deployment

1. **Deploy the required indexes first and confirm them READY.** Reconciliation runs three collection-group queries (`messages.sentAt`, `studySessions.createdAt`, `studySessions.updatedAt`). They are defined in `firestore.indexes.json` and have **not** been deployed. Without them the queries fail, every run logs an exception, and no recovery happens.
   ```bash
   firebase deploy --only firestore:indexes
   firebase firestore:indexes
   ```
2. **Pick the cutover timestamp.** Use a time at or slightly after the moment the new functions begin serving, in UTC.
3. **Set it in the function configuration** so it is present at import time, since the floor is resolved when the module loads.
4. **Deploy Functions**, then confirm the resolved floor in the logs of the first scheduled run before trusting delivery.
5. **Watch the first few scheduled runs.** `retry_notifications` runs every five minutes. Confirm that `notificationEvents` gains markers only for records newer than the cutover.

For a later deployment that does not change the key scheme, keep the existing value. Move it forward only if a rollout gap could have left records notified under code whose markers the new code cannot see.

## Verification

Against the local emulator suite, with no deployment:

```bash
scripts/run_local_fullstack_macos.sh          # macOS; see docs/FREE_DEMO.md
GCLOUD_PROJECT=demo-focusnflow npm run test:transactions
functions/venv/bin/pytest -q functions/tests/test_notification_logic.py
```

`functions/tests/test_firestore_emulator.py` injects a pre-queue interruption against the real Firestore emulator and checks that repeated reconciliation leaves exactly one pending marker. That is the property this cutover protects: recovery must be idempotent.

A green local or CI result here does **not** establish live FCM delivery, live Functions, or a real cutover. None of those have been observed.

## Rollback

Redeploying the previous revision restores the old key scheme. Markers already written under `v2:` keys are then invisible to it, so the same replay hazard applies in reverse for traffic handled by the new code. Prefer rolling forward with a corrected `FNF_RECONCILE_START` over rolling back. `notificationEvents` documents are safe to inspect and delete; a deleted marker means the corresponding send can be queued again.

## What this does not fix

The cutover closes the replay window at deployment. It does not change the recovery limits already recorded in [SECURITY.md](SECURITY.md) and the [evidence handoff](evidence/HANDOFF.md):

* Deleted source documents, overwritten intermediate revisions, records older than the 24-hour lookback, and records past the 200-per-type cap are not recovered.
* A scheduler outage, or disabled and missing indexes, stops recovery entirely.
* Recovery uses **current** membership, so a member who joined after an event can receive a delayed generic alert about it.
* A worker that dies after FCM accepts a send but before Firestore records the outcome can still duplicate that notification. **Exactly-once delivery is not guaranteed.**
* Live FCM delivery, deep links, device permission and foreground display remain unverified.
