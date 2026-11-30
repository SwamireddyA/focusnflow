import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/auth_repository.dart';
import 'profile.dart';

/// users/{uid} is private (rules: owner only). publicProfiles/{uid} holds the
/// name, plus the email only when the user opted in (contact preferences).
class ProfileRepository {
  ProfileRepository(this._db);
  final FirebaseFirestore _db;

  DocumentReference<Map<String, dynamic>> _doc(String uid) => _db.collection('users').doc(uid);

  Stream<UserProfile?> watch(String uid) =>
      _doc(uid).snapshots().map((s) => s.exists ? UserProfile.fromMap(s.data()!) : null);

  Future<void> save(String uid, UserProfile p) async {
    final batch = _db.batch();
    batch.set(_doc(uid), {...p.toMap(), 'updatedAt': FieldValue.serverTimestamp()}, SetOptions(merge: true));
    batch.set(_db.collection('publicProfiles').doc(uid), {
      'displayName': p.displayName,
      if (p.showEmail) 'email': p.email,
    });
    // Offline: the batch is queued locally and synced when the device reconnects.
    await batch.commit();
  }

  Future<void> deleteAccountData(String uid) async {
    final batch = _db.batch()
      ..delete(_doc(uid))
      ..delete(_db.collection('publicProfiles').doc(uid));
    await batch.commit();
  }
}

final profileRepositoryProvider = Provider<ProfileRepository>((ref) => ProfileRepository(FirebaseFirestore.instance));

/// null = signed in but no profile yet (show onboarding).
final profileProvider = StreamProvider<UserProfile?>((ref) {
  final user = ref.watch(authStateProvider).value;
  if (user == null) return Stream.value(null);
  return ref.watch(profileRepositoryProvider).watch(user.uid);
});
