# Implementation and verification status

This document records outstanding work, not proof of deployment or submission readiness.

## Services and test environment

- Firebase project: `focusnflow-gsu-gr-2026`. Firestore and Cloud Functions APIs were disabled or unused when checked. Verify billing and initialize Authentication, Firestore, Storage, Remote Config, Analytics and Crashlytics before deployment.
- Enable email/password and Google sign-in, configure Android signing fingerprints and verify password reset and verified `.edu` access on real accounts.
- Deploy Firestore indexes and rules, Storage rules, callable and Firestore-triggered functions and scheduled expiry. Wait for indexes to finish building. Existing room check-ins created before the expiry field was added need manual migration or checkout; the scheduled job only finds check-ins with `expiresAt`.
- `scripts/seed_demo.py` only creates missing sample records, and its room names and amenities are illustrative. Existing room records may need an explicit update of amenities. Do not present sample occupancy as verified campus data.
- Public profiles created by earlier versions may contain email. Other users cannot read those legacy documents under the new rules; owners must save their profile again to replace them with a name-only document. Group contacts are returned only by a membership-checked callable.
- Notification triggers release their event marker when an attempt raises, but the Python Firestore trigger options do not enable retries through the SDK currently used by CI. Automatic retry is not established; duplicates can occur on redelivery, and partial per-token FCM failures and abrupt termination after the marker are not retried reliably. Validate device tokens, Android notification permission, foreground display, launch from notification, and group membership changes. Never put private content into the public campus announcement topic.
- Storage upload/download, Analytics dashboard events, Crashlytics reporting and symbol upload, Remote Config live switching, emulator tests and the updated release APK require verification on the actual configured project and devices. Release builds currently use the debug signing key and are not suitable for Play Store publication.

## Product and evidence gaps

- The planner evaluation uses synthetic inputs. A missing estimate can use the median of at least three explicitly reported completed-task durations from the same course. A small synthetic estimation check is documented in `docs/evaluation.md`; realistic evaluation and live verification remain. The app shows basic room suggestions, but personalized group recommendations and the complete Master's feature are not yet established.
- Common availability suggestions have code but require all members to use the same local time zone and need device verification. Real campus map integration, a full account deletion process and robust notification retries remain incomplete. Session conflicts, expiry and owner-initiated group deletion have code but still require emulator, interruption and concurrency testing. The last member can use the owner deletion flow instead of leaving.
- The proposal calls for two-device timer synchronization, offline message recovery, room-capacity concurrency and session-change demonstrations. Capture actual results and limitations; passing unit tests is not evidence of these device scenarios.
- A tested APK, accessible slide deck and 20–25 minute video are still needed. Add their real links to the README only after creation and test access as a grader.
