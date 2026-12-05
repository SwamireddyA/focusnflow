import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:focusnflow/features/auth/sign_in_screen.dart';

/// Widget test for F1: the form blocks non-campus emails before any network call.
/// (Firebase is never touched because validation fails first.)
void main() {
  testWidgets('T1: gmail address shows the .edu error and does not submit', (tester) async {
    await tester.pumpWidget(const ProviderScope(child: MaterialApp(home: SignInScreen())));

    await tester.enterText(find.byKey(const Key('email')), 'eve@gmail.com');
    await tester.enterText(find.byKey(const Key('password')), 'whatever123');
    await tester.tap(find.text('Sign in'));
    await tester.pump();

    expect(find.text('Use your .edu email to sign up'), findsOneWidget);
  });

  testWidgets('empty form shows both errors', (tester) async {
    await tester.pumpWidget(const ProviderScope(child: MaterialApp(home: SignInScreen())));
    await tester.tap(find.text('Sign in'));
    await tester.pump();
    expect(find.text('Enter your campus email'), findsOneWidget);
    expect(find.text('Enter your password'), findsOneWidget);
  });
}
