import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/validators.dart';
import 'auth_repository.dart';

/// Wireframe screen 1. Loading, success (auth stream moves on) and failure
/// (inline error text) are all handled here.
class SignInScreen extends ConsumerStatefulWidget {
  const SignInScreen({super.key});

  @override
  ConsumerState<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends ConsumerState<SignInScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _creating = false;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } catch (e) {
      if (mounted) setState(() => _error = AuthRepository.friendlyError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _submit() {
    if (!_form.currentState!.validate()) return;
    final repo = ref.read(authRepositoryProvider);
    _run(() => _creating
        ? repo.signUp(_email.text, _password.text)
        : repo.signIn(_email.text, _password.text));
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: Form(
              key: _form,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Icon(Icons.auto_stories, size: 56, color: theme.colorScheme.primary),
                  const SizedBox(height: 8),
                  Text('FocusNFlow', textAlign: TextAlign.center, style: theme.textTheme.headlineMedium),
                  Text('Study smarter, together', textAlign: TextAlign.center, style: theme.textTheme.bodyMedium),
                  const SizedBox(height: 24),
                  TextFormField(
                    key: const Key('email'),
                    controller: _email,
                    keyboardType: TextInputType.emailAddress,
                    autofillHints: const [AutofillHints.email],
                    decoration: const InputDecoration(labelText: 'Campus email', hintText: 'name@student.gsu.edu'),
                    validator: Validators.campusEmail,
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    key: const Key('password'),
                    controller: _password,
                    obscureText: true,
                    decoration: const InputDecoration(labelText: 'Password'),
                    validator: _creating ? Validators.password : (v) => (v ?? '').isEmpty ? 'Enter your password' : null,
                  ),
                  if (_error != null) ...[
                    const SizedBox(height: 8),
                    Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
                  ],
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _busy ? null : _submit,
                    child: _busy
                        ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2))
                        : Text(_creating ? 'Create account' : 'Sign in'),
                  ),
                  const SizedBox(height: 8),
                  OutlinedButton(
                    onPressed: _busy ? null : () => _run(ref.read(authRepositoryProvider).signInWithGoogle),
                    child: const Text('Continue with Google'),
                  ),
                  if (!_creating)
                    TextButton(
                      onPressed: _busy ? null : () async {
                        final error = Validators.campusEmail(_email.text);
                        if (error != null) {
                          setState(() => _error = error);
                          return;
                        }
                        var sent = false;
                        await _run(() async {
                          await ref.read(authRepositoryProvider).resetPassword(_email.text);
                          sent = true;
                        });
                        if (sent && context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('Password reset email sent.')),
                          );
                        }
                      },
                      child: const Text('Forgot password?'),
                    ),
                  TextButton(
                    onPressed: _busy ? null : () => setState(() => _creating = !_creating),
                    child: Text(_creating ? 'Have an account? Sign in' : 'New here? Create account'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
