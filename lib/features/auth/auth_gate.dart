import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../profile/onboarding_screen.dart';
import '../../core/demo_environment.dart';
import '../notifications/push_registration.dart';
import '../profile/profile_repository.dart';
import 'auth_repository.dart';
import 'sign_in_screen.dart';
import 'verify_email_screen.dart';

/// Widget tests that do not start Firebase override this to false.
final authGateEnabledProvider = Provider<bool>((ref) => true);

/// Wraps the whole router (MaterialApp.router `builder`):
/// signed out -> sign in; unverified -> verify email; no profile -> onboarding;
/// otherwise the normal app with its four tabs.
class AuthGate extends ConsumerWidget {
  const AuthGate({super.key, required this.child, required this.onNotificationOpen});
  final Widget child;
  final void Function(String location) onNotificationOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!ref.watch(authGateEnabledProvider)) return child;
    final auth = ref.watch(authStateProvider);
    return auth.when(
      loading: () =>
          const Scaffold(body: Center(child: CircularProgressIndicator())),
      error: (e, _) => Scaffold(body: Center(child: Text('Sign-in error: $e'))),
      data: (user) {
        if (user == null) return const SignInScreen();
        if (!user.emailVerified)
          return VerifyEmailScreen(email: user.email ?? '');
        final profile = ref.watch(profileProvider);
        return profile.when(
          loading: () =>
              const Scaffold(body: Center(child: CircularProgressIndicator())),
          error: (e, _) => Scaffold(
            body: Center(child: Text('Could not load your profile: $e')),
          ),
          data: (p) => p == null
              ? const OnboardingScreen()
              : useFirebaseEmulators ? child : PushRegistration(
                  key: ValueKey(user.uid),
                  uid: user.uid,
                  onOpen: onNotificationOpen,
                  child: child,
                ),
        );
      },
    );
  }
}
