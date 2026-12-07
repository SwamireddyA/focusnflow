import 'package:flutter/foundation.dart';

/// Opt-in local demo. Never set this flag for a live-project APK.
const useFirebaseEmulators = bool.fromEnvironment('FNF_USE_EMULATORS');

String get emulatorHost => !kIsWeb && defaultTargetPlatform == TargetPlatform.android
    ? '10.0.2.2'
    : 'localhost';
