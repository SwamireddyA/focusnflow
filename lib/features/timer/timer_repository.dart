import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import 'timer_state.dart';

/// One snapshot of the group timer plus how fresh it is.
class TimerSnapshot {
  const TimerSnapshot(
    this.state, {
    required this.fromCache,
    required this.clockOffsetSec,
  });
  final SharedTimerState state;
  final bool fromCache; // true while offline / reconnecting
  final double clockOffsetSec; // server time - local time, estimated

  double serverNow() =>
      DateTime.now().millisecondsSinceEpoch / 1000 + clockOffsetSec;
}

/// Reads timer state from Firestore; changes it only through the
/// `timer_action` Cloud Function (rules deny direct client writes).
class TimerRepository {
  TimerRepository(this._db, this._functions);
  final FirebaseFirestore _db;
  final FirebaseFunctions _functions;
  final _uuid = const Uuid();
  double _offset = 0;

  DocumentReference<Map<String, dynamic>> _ref(
    String courseId,
    String groupId,
  ) => _db
      .collection('courses')
      .doc(courseId)
      .collection('groups')
      .doc(groupId)
      .collection('timer')
      .doc('state');

  Stream<TimerSnapshot> watch(String courseId, String groupId) async* {
    // A Firestore write timestamp describes an event in the past, not the
    // current server time. Use a clock response and midpoint estimate instead.
    try {
      final before = DateTime.now().millisecondsSinceEpoch / 1000;
      final result = await _functions.httpsCallable('server_clock').call();
      final after = DateTime.now().millisecondsSinceEpoch / 1000;
      final server = (result.data['epochSeconds'] as num).toDouble();
      _offset = server - (before + after) / 2;
    } catch (_) {
      // Fall back to the device clock while offline.
      _offset = 0;
    }
    yield* _ref(courseId, groupId)
        .snapshots(includeMetadataChanges: true)
        .map(
          (s) => TimerSnapshot(
            SharedTimerState.fromMap(s.data()),
            fromCache: s.metadata.isFromCache,
            clockOffsetSec: _offset,
          ),
        );
  }

  /// Every call gets a fresh requestId so a retried delivery is applied once.
  Future<void> action(
    String courseId,
    String groupId,
    String action, {
    int? durationSec,
  }) async {
    await _functions.httpsCallable('timer_action').call({
      'courseId': courseId,
      'groupId': groupId,
      'action': action,
      'requestId': _uuid.v4(),
      'durationSec': ?durationSec,
    });
  }
}

final timerRepositoryProvider = Provider<TimerRepository>(
  (ref) => TimerRepository(
    FirebaseFirestore.instance,
    FirebaseFunctions.instanceFor(region: 'us-east1'),
  ),
);

final timerProvider = StreamProvider.family<TimerSnapshot, (String, String)>(
  (ref, ids) => ref.watch(timerRepositoryProvider).watch(ids.$1, ids.$2),
);
