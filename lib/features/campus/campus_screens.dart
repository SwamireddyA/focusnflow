import '../../core/firebase_services.dart';
import 'dart:async';
import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_analytics/firebase_analytics.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../profile/profile_repository.dart';
import '../auth/auth_repository.dart';
import '../planner/planner_repository.dart';
import '../planner/task_item.dart';

final _db = appFirestore;
final _functions = appFunctions;

String roomAvailability({required int? occupancy, required int capacity, required DateTime? lastReport, required DateTime now}) {
  // Emulator and device clocks can differ by a few seconds. A materially
  // future-dated report is still untrusted.
  if (occupancy == null || occupancy < 0 || capacity <= 0 || lastReport == null || lastReport.isAfter(now.add(const Duration(minutes: 2)))) return 'Unknown';
  if (now.difference(lastReport) > const Duration(minutes: 15)) return 'Stale';
  return occupancy >= capacity ? 'Full' : 'Available';
}

Future<void> _action(Map<String, dynamic> data) async {
  await _functions.httpsCallable('campus_action').call(data);
}

void _error(BuildContext context, Object e) {
  final message = e is FirebaseFunctionsException
      ? e.message ?? 'Please try again.'
      : 'Could not complete the action. Check your connection and try again.';
  if (context.mounted) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }
}

class LiveSpacesScreen extends ConsumerStatefulWidget {
  const LiveSpacesScreen({super.key});

  @override
  ConsumerState<LiveSpacesScreen> createState() => _LiveSpacesScreenState();
}

class _LiveSpacesScreenState extends ConsumerState<LiveSpacesScreen> {
  bool fourSeats = false;
  String? amenity;
  Timer? _freshnessTimer;

  @override
  void initState() {
    super.initState();
    _freshnessTimer = Timer.periodic(const Duration(minutes: 1), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _freshnessTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authStateProvider).value;
    if (user == null)
      return const Center(child: Text('Sign in to view study spaces.'));
    return SafeArea(
      child: StreamBuilder<DocumentSnapshot<Map<String, dynamic>>>(
        stream: _db
            .collection('users')
            .doc(user.uid)
            .collection('campus')
            .doc('activeRoom')
            .snapshots(),
        builder: (context, active) =>
            StreamBuilder<QuerySnapshot<Map<String, dynamic>>>(
              stream: _db.collection('rooms').snapshots(),
              builder: (context, snapshot) {
                if (snapshot.hasError || active.hasError)
                  return const Center(
                    child: Text('Unable to load rooms. Check your connection.'),
                  );
                if (!snapshot.hasData || !active.hasData)
                  return const Center(child: CircularProgressIndicator());
                final rooms = snapshot.data!.docs.where((doc) {
                  final room = doc.data();
                  final capacity = (room['capacity'] as num?)?.toInt() ?? 0;
                  final count = (room['occupancy'] as num?)?.toInt();
                  final amenities = List<String>.from(room['amenities'] ?? []);
                  final lastReport = (room['lastReportAt'] as Timestamp?)?.toDate();
                  final status = roomAvailability(occupancy: count, capacity: capacity,
                      lastReport: lastReport, now: DateTime.now());
                  return (!fourSeats || (status == 'Available' && count != null && capacity - count >= 4)) &&
                      (amenity == null || amenities.contains(amenity));
                }).toList();
                final current = active.data!.data()?['roomId'];
                return ListView(
                  padding: const EdgeInsets.all(18),
                  children: [
                    Text(
                      'Study spaces',
                      style: Theme.of(context).textTheme.headlineMedium,
                    ),
                    const SizedBox(height: 8),
                    const Text('Availability is based on student check-ins.'),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: const Icon(Icons.map_outlined),
                      title: const Text('Official GSU campus map'),
                      subtitle: const Text('Opens Georgia State’s interactive building map. Study spaces below are separate student reports.'),
                      trailing: const Icon(Icons.open_in_new),
                      onTap: () async {
                        final opened = await launchUrl(
                          Uri.parse('https://map.concept3d.com/?id=1108#!ct/0'),
                          mode: LaunchMode.externalApplication,
                        );
                        if (!opened && context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('Could not open the campus map.')),
                          );
                        }
                      },
                    ),
                    Wrap(spacing: 8, children: [
                      FilterChip(label: const Text('4+ open seats'), selected: fourSeats,
                        onSelected: (v) => setState(() => fourSeats = v)),
                      for (final option in const ['Quiet', 'Outlets', 'Whiteboard'])
                        FilterChip(label: Text(option), selected: amenity == option,
                          onSelected: (v) => setState(() => amenity = v ? option : null)),
                    ]),
                    if (rooms.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(24),
                        child: Text('No study spaces match these filters.'),
                      ),
                    for (final doc in rooms)
                      Builder(
                        builder: (context) {
                          final room = doc.data();
                          final count =
                              (room['occupancy'] as num?)?.toInt() ?? 0;
                          final capacity =
                              (room['capacity'] as num?)?.toInt() ?? 0;
                          final last = (room['lastReportAt'] as Timestamp?)
                              ?.toDate();
                          final status = roomAvailability(occupancy: (room['occupancy'] as num?)?.toInt(),
                            capacity: capacity, lastReport: last, now: DateTime.now());
                          final here = current == doc.id;
                          return Card(
                            child: ListTile(
                              title: Text(room['name'] as String? ?? doc.id),
                              subtitle: Text(
                                '${room['building'] ?? ''}\n$status · ${room['occupancy'] == null ? 'No occupancy report' : '$count / $capacity occupied'}\n${(room['amenities'] as List? ?? []).join(' · ')}',
                              ),
                              isThreeLine: true,
                              trailing: FilledButton.tonal(
                                onPressed:
                                    (!here &&
                                        (current != null || count >= capacity))
                                    ? null
                                    : () async {
                                        try {
                                          await _action({
                                            'action': here
                                                ? 'check_out'
                                                : 'check_in',
                                            'roomId': doc.id,
                                          });
                                        } catch (e) {
                                          if (context.mounted)
                                            _error(context, e);
                                        }
                                      },
                                child: Text(here ? 'Check out' : 'Check in'),
                              ),
                            ),
                          );
                        },
                      ),
                  ],
                );
              },
            ),
      ),
    );
  }
}

class LiveGroupsScreen extends ConsumerWidget {
  const LiveGroupsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(profileProvider);
    final user = ref.watch(authStateProvider).value;
    final tasks = ref.watch(tasksProvider).value ?? const <TaskItem>[];
    if (user == null)
      return const Center(child: Text('Sign in to view groups.'));
    return SafeArea(
      child: profile.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) =>
            const Center(child: Text('Unable to load your courses.')),
        data: (p) => ListView(
          padding: const EdgeInsets.all(18),
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Study groups',
                    style: Theme.of(context).textTheme.headlineMedium,
                  ),
                ),
                IconButton(
                  onPressed: () =>
                      _create(context, p?.enrolledCourseIds ?? [], user.uid),
                  tooltip: 'Create group',
                  icon: const Icon(Icons.add_circle),
                ),
              ],
            ),
            if (p == null || p.enrolledCourseIds.isEmpty)
              const Text('Select courses in your profile to discover groups.'),
            if (p != null && p.enrolledCourseIds.isNotEmpty)
              const Text('Courses with upcoming tasks appear first. Your tasks stay private.'),
            for (final course in prioritizeCourses(p?.enrolledCourseIds ?? [], tasks, DateTime.now()))
              StreamBuilder<QuerySnapshot<Map<String, dynamic>>>(
                stream: _db
                    .collection('courses')
                    .doc(course)
                    .collection('groups')
                    .snapshots(),
                builder: (context, snapshot) {
                  if (snapshot.hasError)
                    return Text('$course: Unable to load groups.');
                  if (!snapshot.hasData) return const LinearProgressIndicator();
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(top: 16),
                        child: Text(
                          tasks.any((task) => task.status == 'open' && task.courseId == course && task.dueAt.isAfter(DateTime.now()))
                              ? '$course · upcoming task'
                              : course,
                          style: Theme.of(context).textTheme.titleLarge,
                        ),
                      ),
                      if (snapshot.data!.docs.isEmpty)
                        const Text('No groups yet. Create one.'),
                      for (final doc in ([...snapshot.data!.docs.where((doc) => doc.data()['deleting'] != true)]..sort((a, b) {
                        final left = groupRecommendationScore(a.data(), tasks, course, user.uid, DateTime.now());
                        final right = groupRecommendationScore(b.data(), tasks, course, user.uid, DateTime.now());
                        return right.compareTo(left) != 0
                            ? right.compareTo(left)
                            : a.id.compareTo(b.id);
                      })))
                        Builder(
                          builder: (context) {
                            final group = doc.data();
                            final members = List<String>.from(
                              group['memberIds'] ?? [],
                            );
                            final joined = members.contains(user.uid);
                            final max =
                                (group['maxSize'] as num?)?.toInt() ?? 0;
                            return Card(
                              child: ListTile(
                                title: Text(
                                  group['name'] as String? ?? 'Group',
                                ),
                                subtitle: Text('${members.length} / $max members'
                                    '${groupMatchesUpcomingTask(group, tasks, course, DateTime.now()) ? ' · matches an upcoming task' : ''}'),
                                trailing: FilledButton.tonal(
                                  onPressed: !joined && members.length >= max
                                      ? null
                                      : () async {
                                          try {
                                            if (!joined)
                                              await _action({
                                                'action': 'join',
                                                'courseId': course,
                                                'groupId': doc.id,
                                              });
                                            if (!joined) {
                                              try { await FirebaseAnalytics.instance.logEvent(name: 'group_joined'); } catch (_) {}
                                            }
                                            if (context.mounted) {
                                              context.go(
                                                Uri(
                                                  path: '/groups/${doc.id}',
                                                  queryParameters: {
                                                    'course': course,
                                                  },
                                                ).toString(),
                                              );
                                            }
                                          } catch (e) {
                                            if (context.mounted)
                                              _error(context, e);
                                          }
                                        },
                                  child: Text(joined ? 'Open' : 'Join'),
                                ),
                              ),
                            );
                          },
                        ),
                    ],
                  );
                },
              ),
          ],
        ),
      ),
    );
  }

  Future<void> _create(
    BuildContext context,
    List<String> courses,
    String uid,
  ) async {
    if (courses.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Add a course in your profile first.')),
      );
      return;
    }
    final name = TextEditingController();
    var course = courses.first;
    final result = await showDialog<bool>(
      context: context,
      builder: (dialog) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: const Text('Create a study group'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: name,
                maxLength: 60,
                decoration: const InputDecoration(labelText: 'Group name'),
              ),
              DropdownButtonFormField<String>(
                initialValue: course,
                items: [
                  for (final c in courses)
                    DropdownMenuItem(value: c, child: Text(c)),
                ],
                onChanged: (v) => setState(() => course = v ?? course),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialog, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(dialog, true),
              child: const Text('Create'),
            ),
          ],
        ),
      ),
    );
    final value = name.text.trim();
    name.dispose();
    if (result != true || value.isEmpty || !context.mounted) return;
    try {
      await _db.collection('courses').doc(course).collection('groups').add({
        'name': value,
        'ownerId': uid,
        'memberIds': [uid],
        'maxSize': 6,
      });
    } catch (e) {
      if (context.mounted) _error(context, e);
    }
  }
}

/// Rank enrolled courses by the student's nearest upcoming task. Tasks are
/// read from the user's private stream and never sent to other group members.
List<String> prioritizeCourses(List<String> courses, List<TaskItem> tasks, DateTime now) {
  final deadlines = <String, DateTime>{};
  for (final task in tasks) {
    if (task.status != 'open' || !task.dueAt.isAfter(now) || !courses.contains(task.courseId)) continue;
    final old = deadlines[task.courseId];
    if (old == null || task.dueAt.isBefore(old)) deadlines[task.courseId] = task.dueAt;
  }
  final result = [...courses];
  result.sort((a, b) {
    final left = deadlines[a], right = deadlines[b];
    if (left == null && right == null) return a.compareTo(b);
    if (left == null) return 1;
    if (right == null) return -1;
    final byDeadline = left.compareTo(right);
    return byDeadline != 0 ? byDeadline : a.compareTo(b);
  });
  return result;
}

/// A transparent local recommendation: enrolled-course groups whose public
/// name matches a private upcoming task rank higher. Task titles never leave
/// the device or get written to a group document.
bool groupMatchesUpcomingTask(Map<String, dynamic> group, List<TaskItem> tasks, String course, DateTime now) {
  const ignored = {'study', 'group', 'class', 'course', 'project', 'homework', 'assignment', 'team'};
  Set<String> words(String text) => RegExp(r'[a-z0-9]{4,}')
      .allMatches(text.toLowerCase()).map((match) => match.group(0)!).where((word) => !ignored.contains(word)).toSet();
  final groupWords = words(group['name'] as String? ?? '');
  if (groupWords.isEmpty) return false;
  return tasks.any((task) => task.courseId == course && task.status == 'open' && task.dueAt.isAfter(now)
      && groupWords.intersection(words(task.title)).isNotEmpty);
}

int groupRecommendationScore(Map<String, dynamic> group, List<TaskItem> tasks, String course, String uid, DateTime now) {
  if (group['deleting'] == true) return -100;
  final members = List<String>.from(group['memberIds'] ?? []);
  final maxSize = (group['maxSize'] as num?)?.toInt() ?? 0;
  final joined = members.contains(uid);
  if (!joined && (maxSize <= 0 || members.length >= maxSize)) return -50;
  return (joined ? 2 : 1) + (groupMatchesUpcomingTask(group, tasks, course, now) ? 5 : 0);
}

class LiveChatScreen extends StatefulWidget {
  const LiveChatScreen({
    super.key,
    required this.courseId,
    required this.groupId,
  });
  final String courseId;
  final String groupId;

  @override
  State<LiveChatScreen> createState() => _LiveChatScreenState();
}

class _LiveChatScreenState extends State<LiveChatScreen> {
  final input = TextEditingController();
  bool busy = false;
  DocumentReference<Map<String, dynamic>> get group => _db
      .collection('courses')
      .doc(widget.courseId)
      .collection('groups')
      .doc(widget.groupId);

  @override
  void dispose() {
    input.dispose();
    super.dispose();
  }

  Future<void> send() async {
    final text = input.text.trim();
    final uid = appAuth.currentUser?.uid;
    if (text.isEmpty || uid == null || busy) return;
    setState(() => busy = true);
    try {
      await group.collection('messages').add({
        'senderId': uid,
        'text': text,
        'sentAt': FieldValue.serverTimestamp(),
        'deleted': false,
      });
      input.clear();
    } catch (e) {
      if (mounted) _error(context, e);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> propose([String? sessionId]) async {
    final day = await showDatePicker(
      context: context,
      firstDate: DateTime.now(),
      lastDate: DateTime.now().add(const Duration(days: 90)),
      initialDate: DateTime.now(),
    );
    if (day == null || !mounted) return;
    final time = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.now(),
    );
    if (time == null || !mounted) return;
    final start = DateTime(
      day.year,
      day.month,
      day.day,
      time.hour,
      time.minute,
    );
    try {
      await _action({
        'action': sessionId == null ? 'propose_session' : 'revise_session',
        if (sessionId != null) 'sessionId': sessionId,
        'courseId': widget.courseId,
        'groupId': widget.groupId,
        'start': start.toUtc().toIso8601String(),
        'end': start.add(const Duration(hours: 1)).toUtc().toIso8601String(),
      });
    } catch (e) {
      if (mounted) _error(context, e);
    }
  }

  Future<void> showContacts() async {
    try {
      final result = await _functions.httpsCallable('group_contacts').call({
        'courseId': widget.courseId, 'groupId': widget.groupId,
      });
      final contacts = List<Map<String, dynamic>>.from(
        (result.data['contacts'] as List).map((v) => Map<String, dynamic>.from(v as Map)),
      );
      if (!mounted) return;
      await showDialog<void>(context: context, builder: (dialog) => AlertDialog(
        title: const Text('Group contacts'),
        content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, children: [
          for (final contact in contacts)
            ListTile(title: Text(contact['displayName'] as String),
              subtitle: Text(contact['email'] as String? ?? 'Email not shared')),
        ])),
        actions: [TextButton(onPressed: () => Navigator.pop(dialog), child: const Text('Close'))],
      ));
    } catch (e) {
      if (mounted) _error(context, e);
    }
  }

  Future<void> showAvailability() async {
    try {
      final response = await _functions.httpsCallable('group_availability').call({
        'courseId': widget.courseId, 'groupId': widget.groupId,
      });
      final slots = response.data['slots'] as List;
      if (!mounted) return;
      const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
      String clock(int minute) => '${(minute ~/ 60).toString().padLeft(2, '0')}:${(minute % 60).toString().padLeft(2, '0')}';
      await showDialog<void>(context: context, builder: (dialog) => AlertDialog(
        title: const Text('Common weekly availability'),
        content: Text(slots.isEmpty
          ? 'No shared one-hour windows were found. Members can update their availability in Profile.'
          : '${slots.map((s) => '${days[s['weekday'] as int]} ${clock(s['startMinute'] as int)}–${clock(s['endMinute'] as int)}').join('\n')}\n\nTimes are recurring local-time preferences. Existing session conflicts are checked when proposing.'),
        actions: [TextButton(onPressed: () => Navigator.pop(dialog), child: const Text('Close'))],
      ));
    } catch (e) {
      if (mounted) _error(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.courseId.isEmpty)
      return const Center(child: Text('Open this group from the group list.'));
    return SafeArea(
      child: StreamBuilder<DocumentSnapshot<Map<String, dynamic>>>(
        stream: group.snapshots(),
        builder: (context, snapshot) {
          if (snapshot.hasError)
            return const Center(child: Text('Unable to load this group.'));
          if (!snapshot.hasData)
            return const Center(child: CircularProgressIndicator());
          if (!snapshot.data!.exists)
            return const Center(child: Text('Group unavailable.'));
          final g = snapshot.data!.data()!;
          final uid = appAuth.currentUser?.uid;
          if (!(g['memberIds'] as List? ?? []).contains(uid))
            return const Center(
              child: Text('Join this group to open its chat.'),
            );
          return Column(
            children: [
              ListTile(
                leading: IconButton(
                  onPressed: () => context.go('/groups'),
                  icon: const Icon(Icons.arrow_back),
                ),
                title: Text(g['name'] as String? ?? 'Group', maxLines: 1,
                    overflow: TextOverflow.ellipsis),
                subtitle: Text(widget.courseId),
              ),
              Align(
                alignment: Alignment.centerRight,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton(tooltip: 'Group contacts', icon: const Icon(Icons.people_outline), onPressed: showContacts),
                    IconButton(tooltip: 'Common availability', icon: const Icon(Icons.event_available), onPressed: showAvailability),
                    PopupMenuButton<String>(
                      onSelected: (value) async {
                        if (value == 'delete_group') {
                          final confirmed = await showDialog<bool>(context: context, builder: (dialog) => AlertDialog(
                            title: const Text('Delete this group?'),
                            content: const Text('This permanently deletes the group, messages, sessions, and timer for everyone.'),
                            actions: [TextButton(onPressed: () => Navigator.pop(dialog, false), child: const Text('Cancel')),
                              FilledButton(onPressed: () => Navigator.pop(dialog, true), child: const Text('Delete group'))],
                          ));
                          if (confirmed != true || !context.mounted) return;
                        }
                        try {
                          await _action({
                            'action': value == 'leave' || value == 'delete_group' ? value : 'remove_member',
                            'courseId': widget.courseId,
                            'groupId': widget.groupId,
                            if (value != 'leave' && value != 'delete_group') 'memberId': value,
                          });
                          if ((value == 'leave' || value == 'delete_group') && context.mounted) context.go('/groups');
                        } catch (e) {
                          if (context.mounted) _error(context, e);
                        }
                      },
                      itemBuilder: (_) => [
                        const PopupMenuItem(value: 'leave', child: Text('Leave group')),
                        if (g['ownerId'] == uid)
                          const PopupMenuItem(value: 'delete_group', child: Text('Delete group')),
                        if (g['ownerId'] == uid)
                          for (final member in (g['memberIds'] as List).where((m) => m != uid))
                            PopupMenuItem(value: member as String, child: Text('Remove member: $member')),
                      ],
                    ),
                    IconButton(
                      tooltip: 'Propose a one-hour session',
                      icon: const Icon(Icons.event),
                      onPressed: () => propose(),
                    ),
                    IconButton(
                      tooltip: 'Shared focus timer',
                      icon: const Icon(Icons.timer_outlined),
                      onPressed: () => context.go(
                        Uri(
                          path: '/groups/${widget.groupId}/timer',
                          queryParameters: {
                            'course': widget.courseId,
                            'name': g['name'] as String? ?? 'Group',
                          },
                        ).toString(),
                      ),
                    ),
                  ],
                ),
              ),
              StreamBuilder<QuerySnapshot<Map<String, dynamic>>>(
                stream: group
                    .collection('studySessions')
                    .orderBy('start')
                    .snapshots(),
                builder: (context, sessions) {
                  if (sessions.hasError)
                    return const Text('Unable to load study sessions.');
                  final items = sessions.data?.docs ?? [];
                  if (items.isEmpty) return const SizedBox.shrink();
                  return SizedBox(
                    height: 96,
                    child: ListView(
                      scrollDirection: Axis.horizontal,
                      children: [
                        for (final s in items)
                          Builder(
                            builder: (context) {
                              final data = s.data();
                              final start = (data['start'] as Timestamp)
                                  .toDate();
                              final accepted =
                                  (data['acceptedBy'] as List? ?? []).contains(
                                    uid,
                                  );
                              return Card(
                                child: Padding(
                                  padding: const EdgeInsets.all(8),
                                  child: Row(
                                    children: [
                                      Text(
                                        '${data['title']}\n${start.toLocal().toString().substring(0, 16)}',
                                      ),
                                      TextButton(
                                        onPressed: () async {
                                          try {
                                            await _action({
                                              'action': 'respond_session',
                                              'courseId': widget.courseId,
                                              'groupId': widget.groupId,
                                              'sessionId': s.id,
                                              'accept': !accepted,
                                            });
                                          } catch (e) {
                                            if (context.mounted)
                                              _error(context, e);
                                          }
                                        },
                                        child: Text(
                                          accepted ? 'Decline' : 'Accept',
                                        ),
                                      ),
                                      if (data['createdBy'] == uid)
                                        IconButton(tooltip: 'Revise session', icon: const Icon(Icons.edit_calendar),
                                          onPressed: () => propose(s.id)),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
                      ],
                    ),
                  );
                },
              ),
              const Divider(height: 1),
              Expanded(
                child: StreamBuilder<QuerySnapshot<Map<String, dynamic>>>(
                  stream: group
                      .collection('messages')
                      .orderBy('sentAt', descending: true)
                      .limit(100)
                      .snapshots(),
                  builder: (context, messages) {
                    if (messages.hasError)
                      return const Center(
                        child: Text('Unable to load messages.'),
                      );
                    if (!messages.hasData)
                      return const Center(child: CircularProgressIndicator());
                    return ListView(
                      reverse: true,
                      padding: const EdgeInsets.all(12),
                      children: [
                        for (final m in messages.data!.docs)
                          Card(
                            child: ListTile(
                              title: Text(
                                m.data()['deleted'] == true
                                    ? 'Message deleted'
                                    : (m.data()['text'] as String? ?? ''),
                              ),
                              subtitle: Text(
                                m.data()['senderId'] == uid
                                    ? 'You'
                                    : 'Group member',
                              ),
                              trailing: m.data()['senderId'] == uid && m.data()['deleted'] != true
                                  ? IconButton(
                                      tooltip: 'Delete message',
                                      icon: const Icon(Icons.delete_outline),
                                      onPressed: () async {
                                        try {
                                          await m.reference.update({'text': '', 'deleted': true});
                                        } catch (e) {
                                          if (context.mounted) _error(context, e);
                                        }
                                      },
                                    )
                                  : null,
                            ),
                          ),
                      ],
                    );
                  },
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(12),
                child: Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: input,
                        maxLength: 1000,
                        decoration: const InputDecoration(
                          hintText: 'Message',
                          counterText: '',
                        ),
                      ),
                    ),
                    IconButton(
                      tooltip: 'Send message',
                      onPressed: busy ? null : send,
                      icon: const Icon(Icons.send),
                    ),
                  ],
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
