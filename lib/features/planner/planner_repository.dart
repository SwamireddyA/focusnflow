import '../../core/firebase_services.dart';
import 'dart:async';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_remote_config/firebase_remote_config.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import '../../core/demo_environment.dart';

import '../auth/auth_repository.dart';
import '../profile/profile.dart';
import 'local_baseline.dart';
import 'plan_models.dart';
import 'task_item.dart';

/// Data flow for F7: tasks + availability (Firestore) -> generate_plan
/// (Cloud Function) -> users/{uid}/plans/{weekId} -> Plan screen.
/// If the function cannot be reached, a deadline-first plan is computed
/// locally and labelled "Basic plan".
class PlannerRepository {
  PlannerRepository(this._db, this._functions, this._remoteConfig);
  final FirebaseFirestore _db;
  final FirebaseFunctions _functions;
  final FirebaseRemoteConfig? _remoteConfig;

  CollectionReference<Map<String, dynamic>> _tasks(String uid) => _db.collection('users').doc(uid).collection('tasks');

  static String weekId(DateTime weekStart) => DateFormat('yyyy-MM-dd').format(weekStart);

  Stream<List<TaskItem>> watchTasks(String uid) => _tasks(uid)
      .where('status', isEqualTo: 'open')
      .orderBy('dueAt')
      .snapshots()
      .map((q) => [for (final d in q.docs) TaskItem.fromDoc(d.id, d.data())]);

  Future<void> addTask(String uid, TaskItem t) =>
      _tasks(uid).add({...t.toMap(), 'createdAt': FieldValue.serverTimestamp()});

  Future<void> markDone(String uid, String taskId) => _tasks(uid).doc(taskId).update({'status': 'done'});

  Future<void> completeWithDuration(String uid, String taskId, int minutes) async {
    final batch = _db.batch();
    batch.update(_tasks(uid).doc(taskId), {'status': 'done'});
    batch.set(_db.collection('users').doc(uid).collection('sessions').doc(taskId), {
      'taskId': taskId, 'startedAt': Timestamp.fromDate(DateTime.now().subtract(Duration(minutes: minutes))),
      'minutes': minutes, 'completed': true,
    });
    await batch.commit();
  }

  Future<void> deleteTask(String uid, String taskId) => _tasks(uid).doc(taskId).delete();

  Stream<StudyPlan?> watchPlan(String uid, DateTime weekStart) => _db
      .collection('users')
      .doc(uid)
      .collection('plans')
      .doc(weekId(weekStart))
      .snapshots()
      .map((s) => s.exists ? StudyPlan.fromDoc(s.data()!) : null);

  /// Smart mode comes from Remote Config key `planner_mode` (default optimizer),
  /// so the team can switch baseline/heuristic/optimizer without a new APK.
  String smartMode() {
    final v = _remoteConfig?.getString('planner_mode') ?? '';
    return const ['baseline', 'heuristic', 'optimizer'].contains(v) ? v : 'optimizer';
  }

  /// Returns null on success (plan arrives through [watchPlan]) or a local
  /// fallback plan if the server could not be reached.
  Future<StudyPlan?> generate({
    required DateTime weekStart,
    required String mode,
    required List<TaskItem> tasks,
    required List<AvailabilityWindow> availability,
  }) async {
    try {
      await _functions
          .httpsCallable('generate_plan', options: HttpsCallableOptions(timeout: const Duration(seconds: 30)))
          .call({
        'weekStart': weekId(weekStart),
        // The week may begin on the other side of a daylight-saving change.
        'tzOffsetMinutes': weekStart.timeZoneOffset.inMinutes,
        'mode': mode,
      });
      return null;
    } on FirebaseFunctionsException catch (e) {
      if (e.code == 'invalid-argument' || e.code == 'permission-denied' || e.code == 'unauthenticated') rethrow;
      return localDeadlineFirst(tasks: tasks, availability: availability, weekStart: weekStart, now: DateTime.now());
    } on TimeoutException {
      return localDeadlineFirst(tasks: tasks, availability: availability, weekStart: weekStart, now: DateTime.now());
    }
  }
}

final remoteConfigProvider = FutureProvider<FirebaseRemoteConfig?>((ref) async {
  if (useFirebaseEmulators) return null; // No Remote Config emulator.
  try {
    final rc = FirebaseRemoteConfig.instance;
    await rc.setDefaults(const {'planner_mode': 'optimizer'});
    await rc.setConfigSettings(RemoteConfigSettings(
      fetchTimeout: const Duration(seconds: 10),
      minimumFetchInterval: const Duration(minutes: 30),
    ));
    await rc.fetchAndActivate();
    return rc;
  } catch (_) {
    return null; // offline: defaults are used
  }
});

final plannerRepositoryProvider = Provider<PlannerRepository>((ref) => PlannerRepository(
      appFirestore,
      appFunctions,
      ref.watch(remoteConfigProvider).value,
    ));

final tasksProvider = StreamProvider<List<TaskItem>>((ref) {
  final user = ref.watch(authStateProvider).value;
  if (user == null) return Stream.value(const []);
  return ref.watch(plannerRepositoryProvider).watchTasks(user.uid);
});

final currentWeekProvider = Provider<DateTime>((ref) => mondayOf(DateTime.now()));

final planProvider = StreamProvider<StudyPlan?>((ref) {
  final user = ref.watch(authStateProvider).value;
  if (user == null) return Stream.value(null);
  return ref.watch(plannerRepositoryProvider).watchPlan(user.uid, ref.watch(currentWeekProvider));
});
