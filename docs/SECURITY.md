# Security notes

* **Default deny.** `firestore.rules` and `storage.rules` allow only listed paths.
* **Campus accounts only.** Rules require a verified `.edu` email (`email_verified == true`). The app checks the same thing before sign-up, and both Cloud Functions reject non-.edu tokens.
* **Private by default.** `users/{uid}/**` is readable only by its owner. Public profiles contain names only. The `group_contacts` callable checks current membership and returns email only for members who opted in. Legacy public profiles containing email are inaccessible to other users until the owner resaves their profile without it.
* **Validated writes.** Profiles, tasks and messages have fixed field lists (`keys().hasOnly`), type checks and size limits: names up to 60 characters, titles up to 120, messages 1-1000, estimates 0-40 h, difficulty 1-5, due date in the future.
* **Server-only writes.** Plans (AI output), timer state, group membership, study sessions and room check-ins cannot be written by clients (`allow write: if false`). They change only through Cloud Functions, which check auth and membership inside Firestore transactions.
* **Idempotency.** Timer actions carry a `requestId`, and duplicates are ignored. Plans use a deterministic document id.
* **Storage.** Syllabus PDFs live at `syllabi/{uid}/`, are owner-only, `application/pdf` only, and under 10 MB.
* **Secrets.** No secrets are in the repo. Firebase client config (`firebase_options.dart`, `google-services.json`) is public by design. Service-account files, `.env` and keystores are git-ignored.
* **Privacy and deletion.** Sample room data are illustrative. The planner sends no data to third parties, and no LLM sees schedules. Account deletion creates an Admin-owned marker that blocks client access, then removes group contributions and membership, private Firestore collections, Storage files and finally the Auth user. A scheduled worker resumes interrupted cleanup. Do not use this flow with real accounts until its emulator and live interruption/concurrency behavior are verified. The marker remains as a tombstone; notification queues may briefly retain device tokens until they complete or are inspected.
* **External map.** The app opens the official GSU interactive building map in a browser. This does not validate the location or occupancy of sample study rooms.
* **Tests.** `tests/rules/rules.test.mjs` covers allow/deny cases on the emulator, and CI runs it on every PR. The newly added rules and server functions need a fresh test run and live deployment verification.
