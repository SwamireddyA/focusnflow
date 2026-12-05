import 'package:flutter_test/flutter_test.dart';
import 'package:focusnflow/core/validators.dart';
import 'package:focusnflow/features/planner/local_baseline.dart';
import 'package:focusnflow/features/planner/task_item.dart';
import 'package:focusnflow/features/profile/profile.dart';
import 'package:focusnflow/features/timer/timer_state.dart';

void main() {
  group('Validators (F1)', () {
    test('T1: non-.edu email rejected, .edu accepted', () {
      expect(Validators.campusEmail('eve@gmail.com'), 'Use your .edu email to sign up');
      expect(Validators.campusEmail('  Name@Student.GSU.edu '), isNull);
      expect(Validators.campusEmail(''), isNotNull);
      expect(Validators.campusEmail('not-an-email'), isNotNull);
    });
    test('password needs 8+ chars and a number', () {
      expect(Validators.password('short1'), isNotNull);
      expect(Validators.password('longenough'), isNotNull);
      expect(Validators.password('longenough1'), isNull);
    });
  });

  group('Shared timer (F6)', () {
    const base = {
      'status': 'running', 'durationSec': 1500, 'startedAt': 1000.0,
      'pausedAt': null, 'pausedTotalSec': 0, 'pauseCount': 0, 'version': 1,
    };
    test('remaining time comes from server fields', () {
      final s = SharedTimerState.fromMap(Map<String, dynamic>.from(base));
      expect(s.remainingSeconds(1060), 1440);
    });
    test('paused timer is frozen', () {
      final s = SharedTimerState.fromMap({...base, 'status': 'paused', 'pausedAt': 1100.0});
      expect(s.remainingSeconds(1100), s.remainingSeconds(1400));
    });
    test('T9: reconnect after 30 s shows correct time immediately', () {
      final s = SharedTimerState.fromMap(Map<String, dynamic>.from(base));
      expect(s.remainingSeconds(1000 + 30), 1470);
    });
    test('never negative; finished when time is up', () {
      final s = SharedTimerState.fromMap(Map<String, dynamic>.from(base));
      expect(s.remainingSeconds(99999), 0);
      expect(s.finished(99999), isTrue);
      expect(formatRemaining(1470), '24:30');
    });
    test('missing document = idle', () {
      expect(SharedTimerState.fromMap(null).status, 'idle');
    });
  });

  group('Offline basic plan (F7 fallback)', () {
    final monday = DateTime(2026, 11, 30);
    final evenings = [for (var d = 0; d < 7; d++) AvailabilityWindow(weekday: d, startMinute: 17 * 60, endMinute: 22 * 60)];

    TaskItem task(String id, int dueDay, double? hours, {int diff = 3}) => TaskItem(
        id: id, title: id, courseId: 'C', dueAt: monday.add(Duration(days: dueDay, hours: 23)),
        estHours: hours, difficulty: diff);

    test('earliest deadline is planned first and all work fits', () {
      final plan = localDeadlineFirst(
          tasks: [task('late', 5, 2), task('soon', 1, 2)], availability: evenings,
          weekStart: monday, now: monday);
      expect(plan.blocks.first.taskId, 'soon');
      expect(plan.unscheduledHours, isEmpty);
      expect(plan.isBasic, isTrue);
    });
    test('T11: more work than time is reported as unscheduled', () {
      final plan = localDeadlineFirst(
          tasks: [task('big', 0, 10)], availability: evenings, weekStart: monday, now: monday);
      expect(plan.unscheduledHours['big'], 5.0);
    });
    test('missing estimate uses the difficulty default', () {
      final plan = localDeadlineFirst(
          tasks: [task('x', 6, null, diff: 4)], availability: evenings, weekStart: monday, now: monday);
      final hours = plan.blocks.fold<double>(0, (a, b) => a + b.length.inMinutes / 60);
      expect(hours, 5.0);
    });
    test('mondayOf', () {
      expect(mondayOf(DateTime(2026, 12, 3, 15)), DateTime(2026, 11, 30));
    });
  });

  group('Availability grid', () {
    test('cells round-trip to windows', () {
      final cells = {(0, 2), (4, 0)};
      final p = UserProfile(displayName: 'a', email: 'a@x.edu', enrolledCourseIds: const [],
          availability: UserProfile.windowsFromCells(cells), showEmail: false);
      expect(p.selectedCells, cells);
    });
  });
}
