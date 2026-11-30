import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'auth_repository.dart';

/// Security rules require `email_verified == true`, so unverified users stop here.
class VerifyEmailScreen extends ConsumerStatefulWidget {
  const VerifyEmailScreen({super.key, required this.email});
  final String email;

  @override
  ConsumerState<VerifyEmailScreen> createState() => _VerifyEmailScreenState();
}

class _VerifyEmailScreenState extends ConsumerState<VerifyEmailScreen> {
  String? _message;

  Future<void> _check() async {
    final ok = await ref.read(authRepositoryProvider).refreshVerified();
    if (!ok && mounted) setState(() => _message = 'Not verified yet. Open the link in your inbox first.');
  }

  @override
  Widget build(BuildContext context) {
    final repo = ref.read(authRepositoryProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Verify your email')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('We sent a link to ${widget.email}. Open it, then tap the button below.'),
            if (_message != null) ...[const SizedBox(height: 12), Text(_message!)],
            const SizedBox(height: 24),
            FilledButton(onPressed: _check, child: const Text("I've verified")),
            TextButton(
              onPressed: () async {
                await repo.resendVerification();
                if (mounted) setState(() => _message = 'Link sent again.');
              },
              child: const Text('Resend link'),
            ),
            TextButton(onPressed: repo.signOut, child: const Text('Use a different account')),
          ],
        ),
      ),
    );
  }
}
