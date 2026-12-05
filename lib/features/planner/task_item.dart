import 'package:cloud_firestore/cloud_firestore.dart';

/// A study task (planner input), stored at users/{uid}/tasks/{id}.
class TaskItem {
  const TaskItem({
    required this.id,
    required this.title,
    required this.courseId,
    required this.dueAt,
    required this.estHours,
    required this.difficulty,
    this.prerequisiteIds = const [],
    this.status = 'open',
  });

  final String id;
  final String title;
  final String courseId;
  final DateTime dueAt;
  final double? estHours; // null = student left it blank; planner uses a difficulty default
  final int difficulty; // 1..5
  final List<String> prerequisiteIds;
  final String status; // open | done

  /// Same defaults as functions/planner/models.py (documented assumptions).
  static const defaultHoursByDifficulty = {1: 1.0, 2: 2.0, 3: 3.0, 4: 5.0, 5: 8.0};
  double get effectiveHours => estHours ?? defaultHoursByDifficulty[difficulty]!;

  Map<String, dynamic> toMap() => {
        'title': title,
        'courseId': courseId,
        'dueAt': Timestamp.fromDate(dueAt),
        'estHours': estHours,
        'difficulty': difficulty,
        'prerequisiteIds': prerequisiteIds,
        'status': status,
      };

  factory TaskItem.fromDoc(String id, Map<String, dynamic> m) => TaskItem(
        id: id,
        title: m['title'] as String,
        courseId: (m['courseId'] ?? '') as String,
        dueAt: (m['dueAt'] as Timestamp).toDate(),
        estHours: (m['estHours'] as num?)?.toDouble(),
        difficulty: (m['difficulty'] as num).toInt(),
        prerequisiteIds: List<String>.from(m['prerequisiteIds'] ?? const []),
        status: (m['status'] ?? 'open') as String,
      );
}
