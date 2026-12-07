import '../../core/firebase_services.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter/foundation.dart';
import 'package:firebase_crashlytics/firebase_crashlytics.dart';
import 'package:cloud_functions/cloud_functions.dart';

import '../../core/demo_environment.dart';
import '../auth/auth_repository.dart';
import 'onboarding_screen.dart';
import 'profile_repository.dart';
import 'syllabi_screen.dart';

/// Wireframe screen 10: profile, contact preferences, planner settings.
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(profileProvider).value;
    final auth = ref.read(authRepositoryProvider);
    if (profile == null) return const Center(child: CircularProgressIndicator());
    final uid = auth.currentUser!.uid;
    final repo = ref.read(profileRepositoryProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          CircleAvatar(radius: 36, child: Text(profile.displayName.isEmpty ? '?' : profile.displayName[0])),
          const SizedBox(height: 8),
          Text(profile.displayName, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
          Text(profile.email, textAlign: TextAlign.center),
          const Divider(height: 32),
          ListTile(
            title: const Text('Courses and availability'),
            subtitle: Text('${profile.enrolledCourseIds.join(', ')} - ${profile.availability.length} free-time blocks'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context)
                .push(MaterialPageRoute(builder: (_) => OnboardingScreen(existing: profile))),
          ),
          SwitchListTile(
            title: const Text('Show my email to group members'),
            value: profile.showEmail,
            onChanged: (v) => repo.save(uid, profile.copyWith(showEmail: v)),
          ),
          ListTile(
            title: const Text('Private study files'),
            subtitle: const Text('Upload and download PDFs and images'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => SyllabiScreen(uid: uid))),
          ),
          ListTile(
            title: const Text('Daily study cap'),
            subtitle: Slider(
              value: profile.dailyCapHours.clamp(2, 10).toDouble(),
              min: 2,
              max: 10,
              divisions: 8,
              label: '${profile.dailyCapHours.round()} h',
              onChanged: (v) => repo.save(uid, profile.copyWith(dailyCapHours: v.roundToDouble())),
            ),
            trailing: Text('${profile.dailyCapHours.round()} h'),
          ),
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 16),
            child: Text('The cap and the break after 90 minutes of hard work are pacing suggestions, '
                'not medical advice. Change them to fit you.'),
          ),
          const SizedBox(height: 24),
          if (kDebugMode && !useFirebaseEmulators && !kIsWeb && (defaultTargetPlatform == TargetPlatform.android || defaultTargetPlatform == TargetPlatform.iOS))
            TextButton(
              onPressed: () async {
                final confirmed = await showDialog<bool>(context: context, builder: (c) => AlertDialog(
                  title: const Text('Send a test crash?'),
                  content: const Text('This will close the app. Reopen it to send the crash report.'),
                  actions: [TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
                    FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Crash app'))],
                ));
                if (confirmed == true) FirebaseCrashlytics.instance.crash();
              },
              child: const Text('Test Crashlytics (debug)'),
            ),
          OutlinedButton(onPressed: auth.signOut, child: const Text('Sign out')),
          TextButton(
            onPressed: () async {
              final ok = await showDialog<bool>(
                context: context,
                builder: (c) => AlertDialog(
                  title: const Text('Delete your account?'),
                  content: const Text('This permanently removes your sign-in account, private files, tasks and plans. Your group messages and sessions are removed; groups with other members remain. Sign in again first if your last sign-in was over ten minutes ago.'),
                  actions: [
                    TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
                    FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Delete')),
                  ],
                ),
              );
              if (ok == true) {
                try {
                  await appFunctions
                      .httpsCallable('delete_account', options: HttpsCallableOptions(
                        timeout: const Duration(minutes: 10),
                      )).call();
                  await auth.signOut();
                } on FirebaseFunctionsException catch (e) {
                  if (context.mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
                      content: Text(e.message ?? 'Account deletion could not finish. Please try again.'),
                    ));
                  }
                }
              }
            },
            child: Text('Delete account', style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ),
        ],
      ),
    );
  }
}
