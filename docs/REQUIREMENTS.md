# FocusNFlow requirements and evidence

The course project page and the team's proposal are the sources for this checklist. Implemented code and passing automated tests do not establish deployed or device behavior.

| Requirement | Current code/evidence | Remaining work |
| --- | --- | --- |
| Campus sign-in and profile | `lib/features/auth`, `lib/features/profile`, resumable `delete_account` callable and deletion rules | Verify providers, reset, access, persistence, account cleanup and retry on real accounts |
| Rooms and occupancy | `LiveSpacesScreen`, official GSU map link, `campus_action`, scheduled expiry | Verify map launch, actual room data, expiry migration, concurrency and stale-data device tests |
| Course groups | `LiveGroupsScreen`, `campus_action` | Verify recursive deletion, interruption recovery, multi-device capacity and ownership |
| Group messages | `LiveChatScreen`, Firestore rules | Verify offline queue, ordering, deletion and membership revocation on devices |
| Sessions and group availability | `campus_action`, `group_availability` | Test transactional conflict handling, revisions and notifications under concurrent requests |
| Shared timer | `timer_action`, `lib/features/timer`, unit tests | Measure synchronization and reconnect behavior on two devices |
| Featured AI and graduate optimization | `functions/planner`, `eval`, `docs/evaluation.md` | Evaluate new user-reported history heuristic; personalized group recommendations and end-to-end test |
| Authentication, Firestore and Functions | Email/Password and Google enabled; default Firestore database created in `nam5` with rules/indexes deployed and composite indexes READY; Python Functions tested locally | Verify Auth and Firestore with real accounts. Functions require Blaze and are not deployed under the owner's Spark-only decision. |
| Storage and Messaging | `syllabi_screen.dart`, `push_registration.dart`, notification queue and scheduled retry; console says Storage requires Blaze | Verify upload, download, permissions, recovery, duplicates and push on actual devices after service setup |
| Remote Config, Analytics and Crashlytics | Client integrations and debug crash action | Verify live toggle, funnel and crash in console; complete missing event coverage |
| Security and reliability | `firestore.rules`, `storage.rules`, emulator tests | Check deployment, adversarial concurrency and recovery, account deletion, secrets and costs |
| Repository and submission | README, AI usage log, architecture, security and evaluation notes | Final tested APK, presentation and accessible links; live individual ownership evidence |

Current readiness and setup caveats are documented in [READINESS.md](READINESS.md). The room suggestions are based on fresh check-in reports and are not verified campus data or reservations.

## Detailed verification checklist — 2026-12-06

Sources: [official project and graduate rubric](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/index.html), [submission requirements](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/Additional_Requirements.html), [project instructions](https://codd.cs.gsu.edu/~lhenry23/mad/Projects/Project2/fa/v2/Special_Project_Instructions.html), and the team's proposal. Status describes code observed, not acceptance. See the [submission and presentation checklist](SUBMISSION_AND_PRESENTATION.md). An earlier set of three CI jobs passed on PR head `e468ade` (Actions run 47605266805); that historical run does not prove the current head or deployment.

| Requirement | Implementation and automated evidence | Outstanding acceptance evidence / work |
| --- | --- | --- |
| Authentication and owned profiles | Email/Password and Google providers enabled, Android debug-signing fingerprints registered; verified .edu checks, password reset, and server account-deletion workflow in code | Rebuild with refreshed Android configuration and exercise real accounts. Test ownership transfer, private-file removal, interruption/retry, permissions and concurrent activity before trusting deletion. |
| Room discovery and occupancy (C1) | Room filters, transactional check-in/out, expiry and a link to GSU's official interactive building map | Room reports are illustrative until validated; verify map launch, stale/unknown/full states, expiry recovery and concurrent capacity on devices. The official map does not prove room occupancy. |
| Course groups and course-centric data (C2) | Course-scoped groups, enrollment/capacity checks, member exit and owner transfer/removal | Test concurrent membership and authorization; group deletion requires interruption, retry and concurrent activity tests. |
| Messages | Member-only rules, ordered messages and deletion UI | Test invalid/unauthorized access, offline queue/reconnect and deleted content across devices. |
| Sessions and availability (C3) | Transactional sessions, revisions, overlap checks and recurring common windows | Exercise competing transactions and member changes, revisions and notifications. Common availability currently assumes the same local time zone. |
| Shared timer (C4) | Server callable, transaction and pure state tests | Verify unauthorized writes, duplicate/reordered requests, synchronization, actual drift and reconnect on two devices. |
| Featured AI planner | Deadline-first baseline, heuristic, fixed synthetic scenarios and named metrics; Python CI tests | Run end to end on Firebase; verify availability/deadline/time-zone boundaries and accepted sessions. Local fallback does not check group sessions, prerequisites or recovery limits. |
| Master's feature | CP-SAT scheduler, optional user-reported course duration history, room amenity ranking, local group ranking by upcoming-task title overlap and curated GSU resource links selected from the next task | Recommendation evaluation, syllabus content use and end-to-end verification remain. Group names may not describe actual study topics; links do not check availability. History estimate was worse than difficulty default in the five-case synthetic check; no real-student accuracy claim. |
| Master's challenge and evaluation | Baseline, heuristic and optimizer compared in `evaluation.md`; missing/conflicting inputs and synthetic failure case documented | Re-run on final code, verify metrics and failures, analyze uncertainty and time zones, and demonstrate FOC-G1 and FOC-G2 with actual evidence. |
| Firestore and Functions | Default `nam5` database created; rules/indexes deployed and composite indexes READY; rules emulator and three group transaction emulator tests passed; callables and three trigger definitions in code | Verify live access with real accounts. Functions not deployed on Spark; verify at least two triggers and callable behavior after owner permits Blaze. |
| Storage | Private PDF and JPEG/PNG upload/download code with progress; owner-only rules. The user ran the Storage emulator: 2 tests passed for owner access and rejected access/types. | Verify upload, download, permissions and failure on the live service and devices. Content type is client-provided metadata, not byte-level image validation. |
| Messaging | Token registration, topic subscription, foreground alert, deep-link code, queued triggers and a scheduled retry worker | Live delivery and navigation remain unverified; test partial failure, stale tokens, duplicates and interruption. Trigger failures before queue creation can still lose a notification. |
| Remote Config, Analytics, Crashlytics | Client integration and debug crash entry | Demonstrate a live toggle, custom events and dashboard funnel, and a captured symbolicated/deobfuscated test crash. |
| Testing and security | Prior Python, Flutter and rules CI passed at historical PR head `3b49fb9`; local Storage rules passed 3/3 and Firestore group transactions passed 3/3 | Recheck exact final head; add live adversarial, integration, concurrency and failure evidence; review deployment rules and costs. |
| Research and team ownership | Evaluation and architecture notes exist; proposal identifies ownership | Add evidence-backed prior art, trace features/challenges to issues, commits, tests and reviews, and have each owner review and explain their work. |
| Final submission and demonstration | Requirements and limitations documented; fresh release APK built, installed on Android emulator, and observed at sign-in | Exercise authenticated workflows, document environment/signing, create accessible deck and 20–25 minute video; verify all links and both iCollege URLs. Both presenters answer an owned lifecycle question. |

The checked-in Android release configuration currently signs with a debug key. The final APK installed and launched to sign-in on an emulator; this does not establish live Firebase behavior or final submission readiness.
