import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_storage/firebase_storage.dart';

import 'demo_environment.dart';

const demoAppName = 'focusnflow-emulator-demo';

FirebaseApp get dataApp => useFirebaseEmulators
    ? Firebase.app(demoAppName)
    : Firebase.app();

FirebaseAuth get appAuth => FirebaseAuth.instanceFor(app: dataApp);
FirebaseFirestore get appFirestore => FirebaseFirestore.instanceFor(app: dataApp);
FirebaseFunctions get appFunctions => FirebaseFunctions.instanceFor(
      app: dataApp, region: 'us-east1');
FirebaseStorage get appStorage => FirebaseStorage.instanceFor(app: dataApp);
