import 'dart:async';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';

/// Registers this device after sign-in. Session alerts are best-effort;
/// the in-app session list remains the source of truth.
class PushRegistration extends StatefulWidget {
  const PushRegistration({super.key, required this.uid, required this.child, required this.onOpen});
  final String uid;
  final Widget child;
  final void Function(String location) onOpen;

  @override
  State<PushRegistration> createState() => _PushRegistrationState();
}

class _PushRegistrationState extends State<PushRegistration> {
  StreamSubscription<String>? subscription;
  StreamSubscription<RemoteMessage>? foreground;
  StreamSubscription<RemoteMessage>? opened;

  @override
  void initState() {
    super.initState();
    foreground = FirebaseMessaging.onMessage.listen((message) {
      if (!mounted) return;
      ScaffoldMessenger.maybeOf(context)?.showSnackBar(SnackBar(
        content: Text(message.notification?.body ?? 'You have a group update.'),
        action: SnackBarAction(label: 'Open', onPressed: () => open(message)),
      ));
    });
    opened = FirebaseMessaging.onMessageOpenedApp.listen(open);
    register();
  }

  void open(RemoteMessage message) {
    final course = message.data['courseId'];
    final group = message.data['groupId'];
    if (!mounted || course is! String || group is! String || course.isEmpty || group.isEmpty) return;
    widget.onOpen(Uri(path: '/groups/$group', queryParameters: {'course': course}).toString());
  }

  Future<void> register() async {
    try {
      final messaging = FirebaseMessaging.instance;
      final permission = await messaging.requestPermission();
      if (permission.authorizationStatus == AuthorizationStatus.denied) return;
      await messaging.subscribeToTopic('campus_announcements');
      final initial = await messaging.getInitialMessage();
      if (initial != null && mounted) {
        WidgetsBinding.instance.addPostFrameCallback((_) => open(initial));
      }
      final token = await messaging.getToken();
      if (token != null) await save(token);
      if (!mounted) return;
      subscription = messaging.onTokenRefresh.listen((token) {
        save(token);
      });
    } catch (_) {
      // A device without push services can still use sessions in the app.
    }
  }

  Future<void> save(String token) async {
    if (FirebaseAuth.instance.currentUser?.uid != widget.uid) return;
    try {
      await FirebaseFirestore.instance
          .collection('users')
          .doc(widget.uid)
          .update({
            'fcmTokens': FieldValue.arrayUnion([token]),
          });
    } catch (_) {
      // Registration can be retried on the next app launch.
    }
  }

  @override
  void dispose() {
    subscription?.cancel();
    foreground?.cancel();
    opened?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
