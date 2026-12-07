import '../../core/firebase_services.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/validators.dart';
import '../../core/demo_environment.dart';

/// Wraps FirebaseAuth so screens never talk to Firebase directly.
class AuthRepository {
  AuthRepository(this._auth);
  final FirebaseAuth _auth;

  Stream<User?> authStateChanges() => _auth.userChanges();
  User? get currentUser => _auth.currentUser;

  Future<void> signIn(String email, String password) async {
    await _auth.signInWithEmailAndPassword(
      email: email.trim(),
      password: password,
    );
  }

  Future<void> signUp(String email, String password) async {
    final error = Validators.campusEmail(email);
    if (error != null)
      throw FirebaseAuthException(code: 'not-campus-email', message: error);
    final cred = await _auth.createUserWithEmailAndPassword(
      email: email.trim(),
      password: password,
    );
    await cred.user?.sendEmailVerification();
  }

  /// Google sign-in through Firebase's provider flow (no extra plugin).
  /// Non-.edu Google accounts are signed out immediately.
  Future<void> signInWithGoogle() async {
    final cred = await _auth.signInWithProvider(GoogleAuthProvider());
    final email = cred.user?.email ?? '';
    if (Validators.campusEmail(email) != null) {
      await _auth.signOut();
      throw FirebaseAuthException(
        code: 'not-campus-email',
        message: 'Use your .edu Google account',
      );
    }
  }

  Future<void> resendVerification() async =>
      _auth.currentUser?.sendEmailVerification();

  Future<void> resetPassword(String email) async {
    final error = Validators.campusEmail(email);
    if (error != null) {
      throw FirebaseAuthException(code: 'not-campus-email', message: error);
    }
    await _auth.sendPasswordResetEmail(email: email.trim());
  }

  /// Reload so `emailVerified` updates and refresh the ID token so security
  /// rules see `email_verified == true` right away.
  Future<bool> refreshVerified() async {
    await _auth.currentUser?.reload();
    await _auth.currentUser?.getIdToken(true);
    return _auth.currentUser?.emailVerified ?? false;
  }

  Future<void> signOut() async {
    final uid = _auth.currentUser?.uid;
    if (!useFirebaseEmulators) {
      try {
        await FirebaseMessaging.instance.unsubscribeFromTopic('campus_announcements');
        final token = await FirebaseMessaging.instance.getToken();
        if (uid != null && token != null) {
          await appFirestore.collection('users').doc(uid).update({
            'fcmTokens': FieldValue.arrayRemove([token]),
          });
        }
      } catch (_) {
        // Sign-out remains available offline.
      }
    }
    await _auth.signOut();
  }

  static String friendlyError(Object e) {
    if (e is FirebaseAuthException) {
      switch (e.code) {
        case 'not-campus-email':
          return e.message ?? 'Use your .edu email';
        case 'invalid-credential':
        case 'wrong-password':
        case 'user-not-found':
          return 'Email or password is incorrect';
        case 'email-already-in-use':
          return 'An account already exists for that email';
        case 'network-request-failed':
          return 'No connection. Check your internet and try again';
        case 'too-many-requests':
          return 'Too many attempts. Wait a minute and try again';
      }
      return e.message ?? 'Sign-in failed';
    }
    return 'Something went wrong. Try again';
  }
}

final authRepositoryProvider = Provider<AuthRepository>(
  (ref) => AuthRepository(appAuth),
);
final authStateProvider = StreamProvider<User?>(
  (ref) => ref.watch(authRepositoryProvider).authStateChanges(),
);
