# FocusNFlow

Flutter foundation for the Campus Study Organizer proposal. This checkout is
separate from the earlier Adaptive Focus Studio project.

## Current milestone

- Four-tab Plan / Spaces / Groups / Profile navigation with Riverpod and go_router.
- Campus room list with amenity and open-seat filters, and distinct Available,
  Full, Stale (over 15 minutes), and Unknown states.
- Local demo check-in/out, group discovery and creation, and group chat.
- Firebase project and Android/iOS/web app registrations under
  `focusnflow-gsu-gr-2026`. Android initializes Firebase at startup.
- Tests for room freshness, demo capacity boundaries, and tab navigation.

The screens currently use clearly labeled in-memory demo data. A local check-in
does not update other devices, and groups/messages are not persisted. The Plan
tab and map are integration placeholders. Do not demonstrate these as live
Firestore, Cloud Function, FCM, authentication, or AI planner features.

## Run

```bash
flutter pub get
flutter analyze
flutter test
flutter run -d <android-device-id>
```

The Android package is `edu.gsu.focusnflow`. Firebase configuration lives in
`android/app/google-services.json` and `lib/firebase_options.dart`.
An iOS app was registered and its plist downloaded, but the iOS Xcode project
integration and build are not yet verified.

## Next integration work

1. Add Firebase Authentication with a server-enforced campus email policy and
   user profile / course enrollment data.
2. Replace demo room check-ins and group membership with callable Cloud
   Functions using transactions and security rules; test competing requests.
3. Store and stream group messages with member-only rules, server timestamps,
   and an explicit offline delivery test.
4. Add session proposals, FCM reminders, real map data, and the teammate's
   planner and shared timer modules.

The repository's `FocusNFlow-wireframes/` directory and the project proposal
define the intended ten-screen flow. This is an initial build milestone, not
the final submission APK.
