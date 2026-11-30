import '../profile/profile.dart';
import 'plan_models.dart';
import 'task_item.dart';

/// Offline fallback: deadline-first ordering, computed on the phone.
///
/// Mirrors functions/planner/baseline.py so the "basic plan" the user sees
/// when the server is unreachable is the same algorithm used as the
/// evaluation baseline. Pure function - covered by test/local_baseline_test.dart.
StudyPlan localDeadlineFirst({
  required List<TaskItem> tasks,
  required List<AvailabilityWindow> availability,
  required DateTime weekStart, // local Monday 00:00
  required DateTime now,
  int horizonDays = 14,
}) {
  const slot = Duration(minutes: 30);
  // 1. expand weekly windows into concrete 30-minute slots after `now`
  final free = <DateTime>[];
  for (var day = 0; day < horizonDays; day++) {
    final date = DateTime(weekStart.year, weekStart.month, weekStart.day + day);
    final weekday = date.weekday - 1; // DateTime: Monday = 1
    for (final w in availability.where((w) => w.weekday == weekday)) {
      for (var m = w.startMinute; m + 30 <= w.endMinute; m += 30) {
        final s = date.add(Duration(minutes: m));
        if (s.isAfter(now)) free.add(s);
      }
    }
  }
  free.sort();

  // 2. fill earliest free slots in due-date order
  final used = <DateTime>{};
  final assigned = <DateTime, String>{};
  final unscheduled = <String, double>{};
  final open = tasks.where((t) => t.status != 'done' && t.dueAt.isAfter(now)).toList()
    ..sort((a, b) => a.dueAt.compareTo(b.dueAt));
  for (final t in open) {
    var need = (t.effectiveHours * 2).round();
    for (final s in free) {
      if (need == 0) break;
      if (!used.contains(s) && !s.add(slot).isAfter(t.dueAt)) {
        used.add(s);
        assigned[s] = t.id;
        need--;
      }
    }
    if (need > 0) unscheduled[t.id] = need / 2;
  }

  // 3. merge consecutive slots of the same task into blocks
  final starts = assigned.keys.toList()..sort();
  final blocks = <PlanBlock>[];
  for (final s in starts) {
    final id = assigned[s]!;
    if (blocks.isNotEmpty && blocks.last.taskId == id && blocks.last.end == s) {
      blocks[blocks.length - 1] = PlanBlock(taskId: id, start: blocks.last.start, end: s.add(slot));
    } else {
      blocks.add(PlanBlock(taskId: id, start: s, end: s.add(slot)));
    }
  }
  return StudyPlan(mode: 'baseline', blocks: blocks, unscheduledHours: unscheduled, isLocal: true);
}

/// Monday 00:00 (local time) of the week containing [d].
DateTime mondayOf(DateTime d) => DateTime(d.year, d.month, d.day - (d.weekday - 1));
