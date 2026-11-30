import 'package:cloud_firestore/cloud_firestore.dart';

class PlanBlock {
  const PlanBlock({required this.taskId, required this.start, required this.end});
  final String taskId;
  final DateTime start;
  final DateTime end;

  Duration get length => end.difference(start);
}

class PlanIssue {
  const PlanIssue(this.code, this.severity, this.message);
  final String code;
  final String severity;
  final String message;
}

class StudyPlan {
  const StudyPlan({
    required this.mode,
    required this.blocks,
    required this.unscheduledHours,
    this.issues = const [],
    this.metrics = const {},
    this.fallbackUsed = false,
    this.isLocal = false,
  });

  final String mode; // baseline | heuristic | optimizer
  final List<PlanBlock> blocks;
  final Map<String, double> unscheduledHours; // taskId -> hours that did not fit
  final List<PlanIssue> issues;
  final Map<String, num> metrics;
  final bool fallbackUsed; // optimizer failed on the server, heuristic used
  final bool isLocal; // computed on the phone because the server was unreachable

  /// Shown to the user whenever the plan is not the smart server plan.
  bool get isBasic => isLocal || mode == 'baseline';

  /// A task is at risk if any of it is unscheduled or it finishes in the last 24 h.
  bool isAtRisk(String taskId, DateTime dueAt) {
    if ((unscheduledHours[taskId] ?? 0) > 0) return true;
    final mine = blocks.where((b) => b.taskId == taskId);
    if (mine.isEmpty) return true;
    final last = mine.map((b) => b.end).reduce((a, b) => a.isAfter(b) ? a : b);
    return last.isAfter(dueAt.subtract(const Duration(hours: 24)));
  }

  factory StudyPlan.fromDoc(Map<String, dynamic> m) => StudyPlan(
        mode: (m['mode'] ?? 'optimizer') as String,
        blocks: [
          for (final b in (m['blocks'] as List? ?? const []))
            PlanBlock(
              taskId: b['taskId'] as String,
              start: (b['start'] as Timestamp).toDate(),
              end: (b['end'] as Timestamp).toDate(),
            ),
        ],
        unscheduledHours: {
          for (final u in (m['unscheduled'] as List? ?? const []))
            u['taskId'] as String: (u['hours'] as num).toDouble(),
        },
        issues: [
          for (final i in (m['issues'] as List? ?? const []))
            PlanIssue(i['code'] as String, i['severity'] as String, i['message'] as String),
        ],
        metrics: Map<String, num>.from((m['metrics'] as Map?) ?? const {}),
        fallbackUsed: (m['fallbackUsed'] ?? false) as bool,
      );
}
