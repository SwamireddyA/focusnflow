import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../profile/profile_repository.dart';
import '../auth/auth_repository.dart';

final _db = FirebaseFirestore.instance;
final _functions = FirebaseFunctions.instanceFor(region: 'us-east1');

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

class LiveSpacesScreen extends ConsumerWidget {
  const LiveSpacesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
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
                final rooms = snapshot.data!.docs;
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
                    if (rooms.isEmpty)
                      const Padding(
                        padding: EdgeInsets.all(24),
                        child: Text('No study spaces have been added yet.'),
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
                          final stale =
                              last == null ||
                              DateTime.now().difference(last) >
                                  const Duration(minutes: 15);
                          final here = current == doc.id;
                          return Card(
                            child: ListTile(
                              title: Text(room['name'] as String? ?? doc.id),
                              subtitle: Text(
                                '${room['building'] ?? ''}\n$count / $capacity occupied${stale ? ' · report may be stale' : ''}',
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
            for (final course in p?.enrolledCourseIds ?? <String>[])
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
                          course,
                          style: Theme.of(context).textTheme.titleLarge,
                        ),
                      ),
                      if (snapshot.data!.docs.isEmpty)
                        const Text('No groups yet. Create one.'),
                      for (final doc in snapshot.data!.docs)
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
                                subtitle: Text(
                                  '${members.length} / $max members',
                                ),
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
    final uid = FirebaseAuth.instance.currentUser?.uid;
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

  Future<void> propose() async {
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
        'action': 'propose_session',
        'courseId': widget.courseId,
        'groupId': widget.groupId,
        'start': start.toUtc().toIso8601String(),
        'end': start.add(const Duration(hours: 1)).toUtc().toIso8601String(),
      });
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
          final uid = FirebaseAuth.instance.currentUser?.uid;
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
                title: Text(g['name'] as String? ?? 'Group'),
                subtitle: Text(widget.courseId),
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton(
                      tooltip: 'Propose a one-hour session',
                      icon: const Icon(Icons.event),
                      onPressed: propose,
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
