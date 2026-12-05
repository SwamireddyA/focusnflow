# FocusNFlow requirements and evidence

The course project page and the team's proposal are the sources for this checklist. Implemented code and passing automated tests do not establish deployed or device behavior.

| Requirement | Current code/evidence | Remaining work |
| --- | --- | --- |
| Campus sign-in and profile | `lib/features/auth`, `lib/features/profile`, Firestore rules | Verify providers, reset, access and persistence on real accounts; complete account deletion |
| Rooms and occupancy | `LiveSpacesScreen`, `campus_action`, scheduled expiry | Map, expiry migration, concurrency and stale-data device tests |
| Course groups | `LiveGroupsScreen`, `campus_action` | Verify recursive deletion, interruption recovery, multi-device capacity and ownership |
| Group messages | `LiveChatScreen`, Firestore rules | Verify offline queue, ordering, deletion and membership revocation on devices |
| Sessions and group availability | `campus_action`, `group_availability` | Test transactional conflict handling, revisions and notifications under concurrent requests |
| Shared timer | `timer_action`, `lib/features/timer`, unit tests | Measure synchronization and reconnect behavior on two devices |
| Featured AI and graduate optimization | `functions/planner`, `eval`, `docs/evaluation.md` | Evaluate new user-reported history heuristic; personalized group recommendations and end-to-end test |
| Authentication, Firestore and Functions | Firebase client and Python functions; CI tests | Configure and deploy to the correct project; verify with real accounts |
| Storage and Messaging | `syllabi_screen.dart`, `push_registration.dart`, notification triggers | Verify upload, download, permissions and push; improve delivery retry behavior |
| Remote Config, Analytics and Crashlytics | Client integrations and debug crash action | Verify live toggle, funnel and crash in console; complete missing event coverage |
| Security and reliability | `firestore.rules`, `storage.rules`, emulator tests | Check deployment, adversarial concurrency and recovery, account deletion, secrets and costs |
| Repository and submission | README, AI usage log, architecture, security and evaluation notes | Final tested APK, presentation and accessible links; live individual ownership evidence |

Current readiness and setup caveats are documented in [READINESS.md](READINESS.md). The room suggestions are based on fresh check-in reports and are not verified campus data or reservations.
