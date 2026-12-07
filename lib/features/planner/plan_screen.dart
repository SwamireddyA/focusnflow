import '../../core/firebase_services.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:firebase_analytics/firebase_analytics.dart';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:url_launcher/url_launcher.dart';

import '../auth/auth_repository.dart';
import '../profile/profile_repository.dart';
import 'plan_models.dart';
import 'planner_repository.dart';
import 'task_editor.dart';
import 'task_item.dart';

/// Wireframe screen 3: the weekly study plan (F7 Featured AI Logic).
class PlanScreen extends ConsumerStatefulWidget {
  const PlanScreen({super.key});

  @override
  ConsumerState<PlanScreen> createState() => _PlanScreenState();
}

class _PlanScreenState extends ConsumerState<PlanScreen> {
  bool _smart = true;
  bool _busy = false;
  StudyPlan? _localPlan; // set when the server could not be reached
  String? _error;

  Future<void> _completeTask(TaskItem task) async {
    final controller = TextEditingController();
    final result = await showDialog<String>(context: context, builder: (dialog) => AlertDialog(
      title: const Text('Complete task'),
      content: Column(mainAxisSize: MainAxisSize.min, children: [
        const Text('Optionally report how many minutes this task took. Three reported tasks in a course can inform future estimates.'),
        TextField(controller: controller, keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Total minutes (1–300, optional)')),
      ]),
      actions: [TextButton(onPressed: () => Navigator.pop(dialog), child: const Text('Cancel')),
        FilledButton(onPressed: () => Navigator.pop(dialog, controller.text.trim()), child: const Text('Complete'))],
    ));
    controller.dispose();
    if (result == null || !mounted) return;
    final uid = ref.read(authRepositoryProvider).currentUser!.uid;
    final repo = ref.read(plannerRepositoryProvider);
    final minutes = int.tryParse(result);
    if (result.isNotEmpty && (minutes == null || minutes < 1 || minutes > 300)) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Enter a number from 1 to 300.')));
      return;
    }
    try {
      if (minutes == null) { await repo.markDone(uid, task.id); }
      else {
        await repo.completeWithDuration(uid, task.id, minutes);
        try {
          await FirebaseAnalytics.instance.logEvent(name: 'session_completed', parameters: {'minutes': minutes});
        } catch (_) {
          // Analytics must not prevent task completion.
        }
      }
    } catch (_) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Could not complete the task. Try again.')));
    }
  }

  Future<void> _generate() async {
    final repo = ref.read(plannerRepositoryProvider);
    final profile = ref.read(profileProvider).value;
    final tasks = ref.read(tasksProvider).value ?? const [];
    if (profile == null) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final local = await repo.generate(
        weekStart: ref.read(currentWeekProvider),
        mode: _smart ? repo.smartMode() : 'baseline',
        tasks: tasks,
        availability: profile.availability,
      );
      try {
        await FirebaseAnalytics.instance.logEvent(name: 'plan_generated', parameters: {
          'mode': _smart ? repo.smartMode() : 'baseline',
          'fallback': local != null ? 1 : 0,
        });
      } catch (_) { /* Analytics must not block planning. */ }
      if (mounted) setState(() => _localPlan = local);
    } catch (e) {
      if (mounted) setState(() => _error = e is FirebaseFunctionsException
          ? 'Could not make a plan: ${e.message ?? 'Please check your inputs and try again.'}'
          : 'Could not make a plan. Check your connection and try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final tasks = ref.watch(tasksProvider).value ?? const <TaskItem>[];
    final serverPlan = ref.watch(planProvider).value;
    final plan = _localPlan ?? serverPlan;
    final byId = {for (final t in tasks) t.id: t};

    return Scaffold(
      appBar: AppBar(
        title: const Text('This week'),
        actions: [
          IconButton(
            tooltip: 'Re-plan',
            onPressed: _busy ? null : _generate,
            icon: _busy
                ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.refresh),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        tooltip: 'Add task',
        onPressed: () async {
          final uid = ref.read(authRepositoryProvider).currentUser!.uid;
          final courses = ref.read(profileProvider).value?.enrolledCourseIds ?? const <String>[];
          final t = await showTaskEditor(context, courses: courses, existing: tasks);
          if (t != null) await ref.read(plannerRepositoryProvider).addTask(uid, t);
        },
        child: const Icon(Icons.add),
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
        children: [
          SegmentedButton<bool>(
            segments: const [
              ButtonSegment(value: true, label: Text('Smart plan')),
              ButtonSegment(value: false, label: Text('Basic plan')),
            ],
            selected: {_smart},
            onSelectionChanged: (s) {
              setState(() => _smart = s.first);
              _generate();
            },
          ),
          const SizedBox(height: 12),
          if (_error != null) _Banner(text: _error!, error: true),
          if (plan == null)
            _Empty(hasTasks: tasks.isNotEmpty, onPlan: _busy ? null : _generate)
          else ...[
            if (plan.isLocal)
              const _Banner(text: 'Basic plan: sorted by due date. It does not check group sessions, prerequisites or recovery limits. Check for conflicts and re-plan online.'),
            if (plan.fallbackUsed)
              const _Banner(text: 'The optimizer timed out, so the faster planner was used.'),
            for (final i in plan.issues) _Banner(text: i.message, error: i.severity == 'error'),
            _Stats(plan: plan),
            const _SuggestedRooms(),
            _SuggestedResource(tasks: tasks),
            ..._dayGroups(plan, byId),
            if (plan.unscheduledHours.isNotEmpty)
              Card(
                shape: RoundedRectangleBorder(
                  side: BorderSide(color: Theme.of(context).colorScheme.outline),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Text('Unscheduled work — review the notices above and your deadlines:\n${[
                    for (final e in plan.unscheduledHours.entries) '- ${byId[e.key]?.title ?? e.key}: ${e.value} h'
                  ].join('\n')}'),
                ),
              ),
          ],
          const SizedBox(height: 16),
          Text('Open tasks', style: Theme.of(context).textTheme.titleMedium),
          for (final t in tasks)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(t.title),
              subtitle: Text('${t.courseId} - due ${DateFormat('EEE MMM d, h:mm a').format(t.dueAt)} - '
                  '${t.estHours == null ? 'Estimate chosen when planning' : '${t.estHours} h'} - difficulty ${t.difficulty}'),
              trailing: IconButton(
                tooltip: 'Mark done',
                icon: const Icon(Icons.check_circle_outline),
                onPressed: () => _completeTask(t),
              ),
            ),
          const SizedBox(height: 8),
          Text('Difficulty and break rules are suggestions to pace your work, not medical advice.',
              style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }

  List<Widget> _dayGroups(StudyPlan plan, Map<String, TaskItem> byId) {
    final blocks = [...plan.blocks]..sort((a, b) => a.start.compareTo(b.start));
    final out = <Widget>[];
    String? lastDay;
    for (final b in blocks) {
      final local = b.start.toLocal();
      final day = DateFormat('EEEE, MMM d').format(local);
      if (day != lastDay) {
        out.add(Padding(
          padding: const EdgeInsets.only(top: 12, bottom: 4),
          child: Text(day.toUpperCase(), style: Theme.of(context).textTheme.labelMedium),
        ));
        lastDay = day;
      }
      final task = byId[b.taskId];
      final atRisk = task != null && plan.isAtRisk(task.id, task.dueAt);
      out.add(Card(
        child: ListTile(
          title: Text(task == null ? b.taskId : '${task.courseId} - ${task.title}'),
          subtitle: Text('${DateFormat.jm().format(local)} - ${DateFormat.jm().format(b.end.toLocal())}'),
          trailing: atRisk ? const Chip(label: Text('At risk')) : null,
        ),
      ));
    }
    return out;
  }
}

/// Curated university resources, chosen from the next open task on the device.
/// URLs are maintained by GSU; this does not inspect private file contents.
Map<String, String> recommendedResource(List<TaskItem> tasks, DateTime now) {
  final upcoming = tasks.where((task) => task.status == 'open' && task.dueAt.isAfter(now)).toList()
    ..sort((a, b) => a.dueAt.compareTo(b.dueAt));
  if (upcoming.isEmpty) return {
    'name': 'GSU Library study resources',
    'reason': 'Browse verified university study spaces and services.',
    'url': 'https://library.gsu.edu/spaces-and-technology/',
  };
  final task = upcoming.first;
  final title = task.title.toLowerCase();
  if (RegExp(r'\b(essay|paper|writing|report|draft)\b').hasMatch(title)) return {
    'name': 'GSU Writing Studio',
    'reason': 'Your next task involves writing. Check current appointment options.',
    'url': 'https://writingstudio.gsu.edu/',
  };
  if (task.courseId.toUpperCase().startsWith('MATH')) return {
    'name': 'GSU Learning and Tutoring Center',
    'reason': 'Your next task is in a math course. Check current tutoring options.',
    'url': 'https://success.students.gsu.edu/learning-tutoring-center/',
  };
  if (task.courseId.toUpperCase().startsWith('CSC')) return {
    'name': 'GSU Computer Science research guide',
    'reason': 'Your next task is in computer science. Browse the subject guide.',
    'url': 'https://research.library.gsu.edu/computerscience',
  };
  return {
    'name': 'GSU Library study resources',
    'reason': 'Browse university study spaces and academic resources.',
    'url': 'https://library.gsu.edu/spaces-and-technology/',
  };
}

class _SuggestedResource extends StatelessWidget {
  const _SuggestedResource({required this.tasks});
  final List<TaskItem> tasks;

  @override
  Widget build(BuildContext context) {
    final resource = recommendedResource(tasks, DateTime.now());
    return Card(child: ListTile(
      leading: const Icon(Icons.school_outlined),
      title: Text(resource['name']!),
      subtitle: Text('${resource['reason']} Links open GSU pages; availability is not checked.'),
      trailing: const Icon(Icons.open_in_new),
      onTap: () async {
        final opened = await launchUrl(Uri.parse(resource['url']!), mode: LaunchMode.externalApplication);
        if (!opened && context.mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('Could not open the resource.')),
          );
        }
      },
    ));
  }
}

/// Suggestions use the latest reported room data, not a reservation.
List<Map<String, dynamic>> rankSuggestedRooms(
    List<Map<String, dynamic>> candidates, DateTime now, String? preference) {
  final rooms = candidates.where((room) {
    final last = room['lastReport'];
    final capacity = room['capacity'];
    final occupied = room['occupancy'];
    return last is DateTime && !last.isAfter(now.add(const Duration(minutes: 2))) &&
        now.difference(last) <= const Duration(minutes: 15) &&
        capacity is int && occupied is int && occupied >= 0 && capacity > occupied;
  }).toList();
  bool matches(Map<String, dynamic> room) => preference != null &&
      (room['amenities'] as List? ?? []).contains(preference);
  rooms.sort((a, b) {
    final score = (matches(b) ? 1 : 0).compareTo(matches(a) ? 1 : 0);
    return score != 0 ? score : (a['id'] as String).compareTo(b['id'] as String);
  });
  return rooms;
}

class _SuggestedRooms extends StatefulWidget {
  const _SuggestedRooms();

  @override
  State<_SuggestedRooms> createState() => _SuggestedRoomsState();
}

class _SuggestedRoomsState extends State<_SuggestedRooms> {
  String? preferredAmenity;

  @override
  Widget build(BuildContext context) => StreamBuilder<QuerySnapshot<Map<String, dynamic>>>(
    stream: appFirestore.collection('rooms').snapshots(),
    builder: (context, snapshot) {
      if (snapshot.hasError) return const Text('Room suggestions are unavailable.');
      if (!snapshot.hasData) return const SizedBox.shrink();
      final now = DateTime.now();
      final rooms = rankSuggestedRooms(snapshot.data!.docs.map((doc) {
        final room = doc.data();
        return <String, dynamic>{...room, 'id': doc.id,
          'lastReport': (room['lastReportAt'] as Timestamp?)?.toDate(),
          'capacity': (room['capacity'] as num?)?.toInt(),
          'occupancy': (room['occupancy'] as num?)?.toInt()};
      }).toList(), now, preferredAmenity);
      return Card(child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('Suggested study spaces', style: Theme.of(context).textTheme.titleMedium),
          const Text('Choose a preference for this session:'),
          Wrap(spacing: 8, children: [
            for (final amenity in const ['Quiet', 'Outlets', 'Whiteboard'])
              ChoiceChip(label: Text(amenity), selected: preferredAmenity == amenity,
                onSelected: (selected) => setState(() => preferredAmenity = selected ? amenity : null)),
          ]),
          Text(rooms.isEmpty
            ? 'No recently reported open spaces. Check Spaces for all rooms.'
            : rooms.take(3).map((room) {
                final match = preferredAmenity != null && (room['amenities'] as List? ?? []).contains(preferredAmenity);
                return '${room['name'] ?? room['id']}${match ? ' · has $preferredAmenity' : ''}';
              }).join('\n')),
          const Text('Based on recent check-ins; availability may change. Preferences are not saved.'),
        ]),
      ));
    },
  );
}

class _Stats extends StatelessWidget {
  const _Stats({required this.plan});
  final StudyPlan plan;

  @override
  Widget build(BuildContext context) {
    final m = plan.metrics;
    Widget box(String value, String label) => Expanded(
          child: Card(
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Column(children: [
                Text(value, style: Theme.of(context).textTheme.titleMedium),
                Text(label, style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
          ),
        );
    final unscheduled = plan.unscheduledHours.length;
    return Row(children: [
      box('${m['conflicts'] ?? '-'}', 'conflicts'),
      box(m['balance_std_h'] == null ? '-' : '${m['balance_std_h']} h', 'daily spread'),
      box('$unscheduled', 'unscheduled'),
    ]);
  }
}

class _Banner extends StatelessWidget {
  const _Banner({required this.text, this.error = false});
  final String text;
  final bool error;

  @override
  Widget build(BuildContext context) {
    final s = Theme.of(context).colorScheme;
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: error ? s.errorContainer : s.secondaryContainer,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(text),
    );
  }
}

class _Empty extends StatelessWidget {
  const _Empty({required this.hasTasks, required this.onPlan});
  final bool hasTasks;
  final VoidCallback? onPlan;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 32),
        child: Column(children: [
          Text(hasTasks ? 'No plan yet for this week.' : 'Add your first task with the + button.'),
          const SizedBox(height: 12),
          if (hasTasks) FilledButton(onPressed: onPlan, child: const Text('Make my plan')),
        ]),
      );
}
