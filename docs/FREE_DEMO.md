# Free-tools app and Firebase demonstration

This path uses the Firebase Local Emulator Suite for Auth, Firestore, Functions and Storage. It does **not** deploy Functions or Storage to the Spark project. The orange **EMULATOR DEMO** banner identifies the mode in the app. A separate named Firebase app routes those four data services to the isolated `demo-focusnflow` project; the Android default app remains bundled with the live project's client configuration, so Analytics and Crashlytics collection are disabled immediately in Dart and FCM registration/Remote Config fetching are bypassed. No Analytics, Crashlytics, FCM or Remote Config emulator is provided here; their console behaviors require separate live evidence. Never present emulator results as live deployment.

## Repeatable automated evidence

Prerequisites: Flutter SDK, Android SDK and emulator, Java 21, Node 20, Python 3.12, and Firebase CLI dependencies (`npm install`). From the FocusNFlow repository:

```bash
python3.12 -m venv functions/venv
functions/venv/bin/pip install -r functions/requirements.txt pytest
npm run test:rules
npm run test:storage
GCLOUD_PROJECT=demo-focusnflow npm run test:transactions
npm run test:full-stack
flutter analyze --no-fatal-infos
flutter test
```

`test:full-stack` starts the isolated `demo-focusnflow` Auth, Firestore, Functions and Storage emulators. Three cases test authenticated callable HTTP requests, room capacity, group membership, timer replay and authorization, session conflict/revision, account cleanup and group deletion, plus Firestore-triggered queue records for a message, new session and revision. The test users have no FCM tokens, so it does not prove push delivery. The scheduled jobs need a Pub/Sub emulator and separate tests. CI runs this suite on Python 3.12.

### On macOS, run the full-stack suite through the helper script

```bash
scripts/run_local_fullstack_macos.sh          # all three cases
scripts/run_local_fullstack_macos.sh -k account_deletion -v
```

`npm run test:full-stack` does not work unmodified on macOS, for two reasons that are both test-environment problems rather than product defects:

1. The Firebase CLI resolves the Python runtime by invoking `python3.12` **inside** `functions/venv`, because the config declares `"runtime": "python312"`. A venv built from another minor version has no such binary, so discovery fails with `Failed to find location of Firebase Functions SDK` and the emulator loads **zero** function definitions. Calls then report `Function us-east1-<name> does not exist, valid functions are:` followed by an empty list.
2. functions-framework serves through gunicorn, which forks a worker. On macOS the forked child aborts on Objective-C fork safety (`+[NSMutableString initialize] may have been in progress in another thread when fork() was called`) during the Storage Admin SDK call in `purge_account`, and gunicorn reports `Worker ... was sent SIGKILL`. The callable returns `{'code': 'ECONNRESET'}`. This is **not** Python-version specific: it reproduces identically on Python 3.11.15 and 3.14.4, and the same Storage call succeeds in an ordinary non-forked process. `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` only suppresses the abort message; the worker still dies. Linux CI has no Objective-C runtime and is unaffected.

The script supplies the `python3.12` binary name and serves through the non-forking Flask development server (`functions-framework --debug`). Both changes live inside the git-ignored `functions/venv`; no product code is modified and nothing here is used by CI or deployment. It also prefers the untracked `firebase.emulator.local.json` (Firestore on 8084) when present, because stale emulators from earlier sessions commonly still hold ports 8080–8083 on a development machine. A green local run here is emulator evidence only.

## Manual Android walkthrough

In one terminal, run `npm install` and create the Python environment above, then:

```bash
firebase emulators:start --config firebase.emulator.json \
  --only auth,firestore,functions,storage --project demo-focusnflow
```

In another terminal, create disposable accounts and illustrative records **only while those emulators are running**:

```bash
GCLOUD_PROJECT=demo-focusnflow \
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 \
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 \
functions/venv/bin/python scripts/prepare_emulator_demo.py
```

The script writes two random account credentials to `/tmp/focusnflow-demo-accounts.json` with owner-only permissions and prints none. Read that file privately on the testing machine, sign in as each account, then delete the file when finished. The accounts use `example.edu` and are marked verified **inside the emulator**; they do not establish ownership of actual campus addresses. The courses and rooms are illustrative, not verified GSU availability.

Start an Android emulator and run the app from a third terminal:

```bash
flutter devices
flutter run -d <emulator-id> --dart-define=FNF_USE_EMULATORS=true
```

If installation reports `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, that emulator already has the same package signed by a different certificate. Use a fresh disposable AVD, or first confirm that its existing app data can be discarded before uninstalling the old package. Do not delete a user's app data just to complete a demo.

The Android app reaches the host emulators through `10.0.2.2`. Android's network security configuration permits cleartext only to that emulator address and denies other cleartext destinations. On an actual device that address will not work; use an Android emulator or update the local host mapping explicitly. Confirm the orange banner before entering a demo account. On each account, finish onboarding and enroll in the same seeded course. Create and join a group, send and delete a message, propose/accept/revise a session, start/pause a shared timer, report room occupancy and try a full-room check-in. Restart one app offline and reconnect to observe message and timer state. Test account/group deletion only with disposable demo records. Record the emulator host ports, APK commit, expected/actual outcomes and failures; capture screenshots only after observing them.

If port 8080 is occupied by another local Firestore emulator, run the complete suite on a different Firestore port in a temporary copy of `firebase.emulator.json` kept alongside the original. For example, change only `emulators.firestore.port` to `8081`, set `FIRESTORE_EMULATOR_HOST=127.0.0.1:8081` when seeding, and build/run Android with both `--dart-define=FNF_USE_EMULATORS=true` and `--dart-define=FNF_FIRESTORE_EMULATOR_PORT=8081`. The default remains 8080. Never aim a demo build at a production database.

`flutter build apk --release --dart-define=FNF_USE_EMULATORS=true` makes a **demo-only** APK tied to local emulator ports. A normal APK built without that flag uses the live Firebase project and is not equivalent. Do not distribute the demo APK as a live Firebase build or include demo credentials in the repository, screenshots, logs, video or presentation.

The current CI artifact `focusnflow-emulator-demo-8082-apk` is compiled for **Firestore port 8082** because local ports 8080 and 8081 were occupied during the Android walkthrough. To use that artifact, start all four local services with Firestore set to 8082 in a temporary config, and seed with `FIRESTORE_EMULATOR_HOST=127.0.0.1:8082`. This CI artifact is retained for seven days and uses CI debug signing. Install it on a clean AVD or re-sign a local copy with the certificate already installed on your disposable emulator; never include signing material or credentials in the repository. The default source build without the port override still uses 8080.

The [stable emulator-only prerelease APK](https://github.com/SwamireddyA/focusnflow/releases/download/emulator-demo-2026-12-08/app-release.apk) contains the same raw CI artifact from code head `02f69d0` (SHA-256 `965a07f92a5219dac3413b36d19b49fd473eaf68d6a5a7d5253881731ee052db`). It is debug-signed and requires a clean AVD or a matching installed certificate. The observed authenticated walkthrough used an offline re-signed copy on a pre-existing AVD; the app code and Firebase emulator configuration are the same.

## Remaining independent live evidence

The Spark project has Firestore and Auth enabled, but real `.edu` sign-in and two-device flows have not been observed. Remote Config version 1 is published with `planner_mode=optimizer`; its client fetch and live toggle have not been observed. Analytics is not yet enabled in the console; its setup asks the owner to accept Google Analytics terms and creates a linked Analytics account. A live dashboard funnel and Crashlytics test report still require a suitable device and owner setup. FCM has no emulator and needs a physical or supported device plus actual server delivery for a live claim. The project remains draft until the rubric and final artifacts are checked against actual evidence.
