import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_analytics/firebase_analytics.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_crashlytics/firebase_crashlytics.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'features/auth/auth_gate.dart';
import 'features/campus/campus_screens.dart';
import 'features/planner/plan_screen.dart';
import 'features/profile/profile_screen.dart';
import 'features/timer/shared_timer_screen.dart';
import 'core/demo_environment.dart';
import 'core/firebase_services.dart';
import 'firebase_options.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final options = DefaultFirebaseOptions.currentPlatform;
  await Firebase.initializeApp(options: options);
  if (useFirebaseEmulators) {
    // Android can initialize the default app before Dart. Disable its
    // optional telemetry immediately, before creating any demo services.
    if (!kIsWeb) {
      await FirebaseAnalytics.instance.setAnalyticsCollectionEnabled(false);
      await FirebaseCrashlytics.instance.setCrashlyticsCollectionEnabled(false);
    }
    // The Android default app is configured from google-services.json and
    // cannot be deleted. Use a named app for every demo data service instead.
    await Firebase.initializeApp(name: demoAppName, options: options.copyWith(
      projectId: 'demo-focusnflow',
      storageBucket: 'demo-focusnflow.appspot.com',
    ));
    final host = emulatorHost;
    await appAuth.useAuthEmulator(host, 9099);
    appFirestore.useFirestoreEmulator(
      host,
      const int.fromEnvironment('FNF_FIRESTORE_EMULATOR_PORT', defaultValue: 8080),
    );
    appFunctions.useFunctionsEmulator(host, 5001);
    await appStorage.useStorageEmulator(host, 9199);
    // There are no Analytics, Crashlytics or FCM emulators.
  } else if (!kIsWeb && (defaultTargetPlatform == TargetPlatform.android || defaultTargetPlatform == TargetPlatform.iOS)) {
    FlutterError.onError = FirebaseCrashlytics.instance.recordFlutterFatalError;
    PlatformDispatcher.instance.onError = (error, stack) {
      FirebaseCrashlytics.instance.recordError(error, stack, fatal: true);
      return true;
    };
  }
  // Offline-first: reads come from the cache and writes queue until reconnect.
  appFirestore.settings = const Settings(persistenceEnabled: true);
  runApp(const ProviderScope(child: FocusNFlowApp()));
}

const ink = Color(0xFF14313D);
const teal = Color(0xFF087F73);
const canvas = Color(0xFFF2F7F5);

enum RoomStatus { available, full, stale, unknown }

class StudyRoom {
  const StudyRoom(
    this.id,
    this.name,
    this.building,
    this.capacity,
    this.occupancy,
    this.amenities,
    this.lastReportAt,
  );
  final String id, name, building;
  final int capacity;
  final int? occupancy;
  final Set<String> amenities;
  final DateTime? lastReportAt;

  RoomStatus statusAt(DateTime now) {
    if (lastReportAt == null || occupancy == null) return RoomStatus.unknown;
    if (now.difference(lastReportAt!) > const Duration(minutes: 15)) {
      return RoomStatus.stale;
    }
    return occupancy! >= capacity ? RoomStatus.full : RoomStatus.available;
  }

  StudyRoom report(int count, DateTime now) =>
      StudyRoom(id, name, building, capacity, count, amenities, now);
}

class StudyGroup {
  const StudyGroup(
    this.id,
    this.name,
    this.course,
    this.members,
    this.maxSize,
    this.joined,
  );
  final String id, name, course;
  final int members, maxSize;
  final bool joined;
  StudyGroup join() => StudyGroup(id, name, course, members + 1, maxSize, true);
}

class CampusState {
  const CampusState(this.rooms, this.groups, this.messages, this.checkedIn);
  final List<StudyRoom> rooms;
  final List<StudyGroup> groups;
  final Map<String, List<String>> messages;
  final String? checkedIn;
}

final campusProvider = NotifierProvider<CampusStore, CampusState>(
  CampusStore.new,
);

class CampusStore extends Notifier<CampusState> {
  @override
  CampusState build() {
    final now = DateTime.now();
    return CampusState(
      [
        StudyRoom('library', 'Library North 3F', 'University Library', 10, 6, {
          'Whiteboard',
          'Outlets',
          'Quiet',
        }, now.subtract(const Duration(minutes: 1))),
        StudyRoom(
          'aderhold',
          'Aderhold 201',
          'Aderhold Learning Center',
          10,
          10,
          {'Outlets'},
          now,
        ),
        StudyRoom('student', 'Student Center B', 'Student Center', 12, 4, {
          'Whiteboard',
          'Outlets',
        }, now.subtract(const Duration(minutes: 22))),
        const StudyRoom(
          'langdale',
          'Langdale Hall Lounge',
          'Langdale Hall',
          8,
          null,
          {'Quiet'},
          null,
        ),
      ],
      [
        const StudyGroup(
          'algorithms',
          'Algorithms study group',
          'CSC 6520',
          4,
          6,
          true,
        ),
        const StudyGroup('flutter', 'Flutter crew', 'CSC 6360', 6, 6, false),
        const StudyGroup('systems', 'Systems review', 'CSC 6520', 2, 5, false),
      ],
      {
        'algorithms': ['Anyone done Q3?', 'Yes, will explain Tuesday.'],
      },
      null,
    );
  }

  bool toggleCheckIn(String id) {
    final room = state.rooms.firstWhere((item) => item.id == id);
    final now = DateTime.now();
    final leaving = state.checkedIn == id;
    if (!leaving &&
        (state.checkedIn != null ||
            room.statusAt(now) != RoomStatus.available)) {
      return false;
    }
    state = CampusState(
      [
        for (final item in state.rooms)
          item.id == id
              ? item.report(
                  leaving
                      ? (item.occupancy! - 1).clamp(0, item.capacity)
                      : item.occupancy! + 1,
                  now,
                )
              : item,
      ],
      state.groups,
      state.messages,
      leaving ? null : id,
    );
    return true;
  }

  bool joinGroup(String id) {
    final group = state.groups.firstWhere((item) => item.id == id);
    if (group.joined || group.members >= group.maxSize) return false;
    state = CampusState(
      state.rooms,
      [for (final item in state.groups) item.id == id ? item.join() : item],
      state.messages,
      state.checkedIn,
    );
    return true;
  }

  void createGroup(String name, String course) {
    final group = StudyGroup(
      'group-${DateTime.now().microsecondsSinceEpoch}',
      name,
      course,
      1,
      6,
      true,
    );
    state = CampusState(
      state.rooms,
      [...state.groups, group],
      state.messages,
      state.checkedIn,
    );
  }

  void sendMessage(String id, String text) {
    final value = text.trim();
    final group = state.groups.firstWhere((item) => item.id == id);
    if (!group.joined || value.isEmpty || value.length > 1000) return;
    state = CampusState(state.rooms, state.groups, {
      ...state.messages,
      id: [...?state.messages[id], value],
    }, state.checkedIn);
  }
}

final router = GoRouter(
  routes: [
    ShellRoute(
      builder: (context, state, child) => AppShell(child: child),
      routes: [
        GoRoute(path: '/', redirect: (context, state) => '/plan'),
        GoRoute(path: '/plan', builder: (context, state) => const PlanScreen()),
        GoRoute(
          path: '/spaces',
          builder: (context, state) => const LiveSpacesScreen(),
        ),
        GoRoute(
          path: '/groups',
          builder: (context, state) => const LiveGroupsScreen(),
          routes: [
            GoRoute(
              path: ':id',
              builder: (context, state) =>
                  LiveChatScreen(groupId: state.pathParameters['id']!, courseId: state.uri.queryParameters['course'] ?? ''),
              routes: [
                // Shared focus timer (F6, Swamireddy). Course id has no spaces,
                // e.g. CSC6520, matching courses/{courseId} in Firestore.
                GoRoute(
                  path: 'timer',
                  builder: (context, state) => SharedTimerScreen(
                    courseId: state.uri.queryParameters['course'] ?? '',
                    groupId: state.pathParameters['id']!,
                    groupName: state.uri.queryParameters['name'] ?? 'Group',
                  ),
                ),
              ],
            ),
          ],
        ),
        GoRoute(
          path: '/profile',
          builder: (context, state) => const ProfileScreen(),
        ),
      ],
    ),
  ],
);

class FocusNFlowApp extends StatelessWidget {
  const FocusNFlowApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp.router(
    title: 'FocusNFlow',
    routerConfig: router,
    debugShowCheckedModeBanner: false,
    // Sign in, verify email and onboarding come before the tabs (F1).
    builder: (context, child) {
      final gated = AuthGate(child: child ?? const SizedBox.shrink(), onNotificationOpen: router.go);
      return useFirebaseEmulators
          ? Banner(message: 'EMULATOR DEMO', location: BannerLocation.topEnd,
              color: Colors.deepOrange, child: gated)
          : gated;
    },
    theme: ThemeData(
      useMaterial3: true,
      scaffoldBackgroundColor: canvas,
      colorScheme: ColorScheme.fromSeed(seedColor: teal),
      appBarTheme: const AppBarTheme(
        backgroundColor: canvas,
        foregroundColor: ink,
      ),
      cardTheme: CardThemeData(
        color: Colors.white,
        elevation: 0,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
      ),
    ),
  );
}

class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.child});
  final Widget child;
  @override
  Widget build(BuildContext context) {
    final path = GoRouterState.of(context).uri.path;
    final index = path.startsWith('/spaces')
        ? 1
        : path.startsWith('/groups')
        ? 2
        : path.startsWith('/profile')
        ? 3
        : 0;
    return Scaffold(
      body: child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: index,
        onDestinationSelected: (value) =>
            context.go(['/plan', '/spaces', '/groups', '/profile'][value]),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.calendar_month_outlined),
            label: 'Plan',
          ),
          NavigationDestination(
            icon: Icon(Icons.place_outlined),
            label: 'Spaces',
          ),
          NavigationDestination(
            icon: Icon(Icons.groups_outlined),
            label: 'Groups',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline),
            label: 'Profile',
          ),
        ],
      ),
    );
  }
}

class Heading extends StatelessWidget {
  const Heading(this.title, this.subtitle, {super.key});
  final String title, subtitle;
  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(20, 22, 20, 16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: Theme.of(context).textTheme.headlineMedium
              ?.copyWith(color: ink, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 4),
        Text(subtitle, style: const TextStyle(color: Colors.black54)),
      ],
    ),
  );
}

// PlanScreen now lives in lib/features/planner/plan_screen.dart (AI planner, F7).

class SpacesScreen extends ConsumerStatefulWidget {
  const SpacesScreen({super.key});
  @override
  ConsumerState<SpacesScreen> createState() => _SpacesScreenState();
}

class _SpacesScreenState extends ConsumerState<SpacesScreen> {
  String? amenity;
  bool fourSeats = false;
  @override
  Widget build(BuildContext context) {
    final data = ref.watch(campusProvider);
    final now = DateTime.now();
    final rooms = data.rooms
        .where(
          (room) =>
              (amenity == null || room.amenities.contains(amenity)) &&
              (!fourSeats ||
                  (room.statusAt(now) == RoomStatus.available &&
                      room.capacity - room.occupancy! >= 4)),
        )
        .toList();
    return SafeArea(
      child: ListView(
        children: [
          const Heading(
            'Study spaces',
            'Find the right spot before you head over.',
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Card(
              child: SizedBox(
                height: 140,
                child: Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: const [
                      Icon(Icons.map_outlined, size: 42, color: teal),
                      SizedBox(height: 8),
                      Text('Campus map connects here'),
                      Text(
                        'Browse rooms below',
                        style: TextStyle(color: Colors.black54),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.fromLTRB(16, 10, 16, 8),
            child: Row(
              children: [
                FilterChip(
                  label: const Text('4+ open seats'),
                  selected: fourSeats,
                  onSelected: (value) => setState(() => fourSeats = value),
                ),
                for (final option in const [
                  'Whiteboard',
                  'Outlets',
                  'Quiet',
                ]) ...[
                  const SizedBox(width: 8),
                  FilterChip(
                    label: Text(option),
                    selected: amenity == option,
                    onSelected: (value) =>
                        setState(() => amenity = value ? option : null),
                  ),
                ],
              ],
            ),
          ),
          for (final room in rooms) roomCard(room, data.checkedIn, now),
          if (rooms.isEmpty)
            const Padding(
              padding: EdgeInsets.all(28),
              child: Text('No rooms match these filters.'),
            ),
          const Padding(
            padding: EdgeInsets.all(20),
            child: Text(
              'Demo occupancy only. Live check-ins need Firebase transactions.',
              style: TextStyle(color: Colors.black54),
            ),
          ),
        ],
      ),
    );
  }

  Widget roomCard(StudyRoom room, String? checkedIn, DateTime now) {
    final status = room.statusAt(now);
    final isHere = checkedIn == room.id;
    final label = switch (status) {
      RoomStatus.available => 'Available',
      RoomStatus.full => 'Full',
      RoomStatus.stale => 'Stale',
      RoomStatus.unknown => 'Unknown',
    };
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      room.name,
                      style: const TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                  Chip(label: Text(label)),
                ],
              ),
              Text(
                room.building,
                style: const TextStyle(color: Colors.black54),
              ),
              const SizedBox(height: 8),
              Text(
                status == RoomStatus.unknown
                    ? 'No report yet'
                    : status == RoomStatus.stale
                    ? 'Last report over 15 minutes ago'
                    : '${room.occupancy} / ${room.capacity} seats occupied',
              ),
              const SizedBox(height: 8),
              Text(
                room.amenities.join('  ·  '),
                style: const TextStyle(color: teal),
              ),
              if (status == RoomStatus.available || isHere) ...[
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: () {
                      if (!ref
                          .read(campusProvider.notifier)
                          .toggleCheckIn(room.id)) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(
                            content: Text(
                              'Check out of your current room first.',
                            ),
                          ),
                        );
                      }
                    },
                    child: Text(isHere ? 'Check out' : 'Check in'),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class GroupsScreen extends ConsumerStatefulWidget {
  const GroupsScreen({super.key});
  @override
  ConsumerState<GroupsScreen> createState() => _GroupsScreenState();
}

class _GroupsScreenState extends ConsumerState<GroupsScreen> {
  bool discover = false;
  @override
  Widget build(BuildContext context) {
    final groups = ref
        .watch(campusProvider)
        .groups
        .where((group) => group.joined != discover)
        .toList();
    return SafeArea(
      child: ListView(
        children: [
          Heading(
            'Study groups',
            discover
                ? 'Find classmates in your course.'
                : 'Keep course conversations together.',
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: Row(
              children: [
                Expanded(
                  child: SegmentedButton<bool>(
                    segments: const [
                      ButtonSegment(value: false, label: Text('My groups')),
                      ButtonSegment(value: true, label: Text('Discover')),
                    ],
                    selected: {discover},
                    onSelectionChanged: (value) =>
                        setState(() => discover = value.first),
                  ),
                ),
                IconButton(
                  tooltip: 'Create group',
                  icon: const Icon(Icons.add_circle, color: teal),
                  onPressed: createGroup,
                ),
              ],
            ),
          ),
          for (final group in groups)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 5),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        group.course,
                        style: const TextStyle(
                          color: teal,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      Text(
                        group.name,
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text('${group.members} / ${group.maxSize} members'),
                      const SizedBox(height: 10),
                      SizedBox(
                        width: double.infinity,
                        child: FilledButton.tonal(
                          onPressed: discover
                              ? group.members >= group.maxSize
                                    ? null
                                    : () {
                                        if (ref
                                            .read(campusProvider.notifier)
                                            .joinGroup(group.id)) {
                                          context.go('/groups/${group.id}');
                                        }
                                      }
                              : () => context.go('/groups/${group.id}'),
                          child: Text(
                            discover
                                ? group.members >= group.maxSize
                                      ? 'Full'
                                      : 'Join group'
                                : 'Open chat',
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          if (groups.isEmpty)
            const Padding(
              padding: EdgeInsets.all(28),
              child: Text('No groups here yet. Create or discover one.'),
            ),
          const Padding(
            padding: EdgeInsets.all(20),
            child: Text(
              'Demo groups only. Enrollment and size limits need server enforcement.',
              style: TextStyle(color: Colors.black54),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> createGroup() async {
    final name = TextEditingController();
    String course = 'CSC 6360';
    final result = await showDialog<bool>(
      context: context,
      builder: (dialog) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Create a group'),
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
                decoration: const InputDecoration(labelText: 'Course'),
                items: const ['CSC 6360', 'CSC 6520']
                    .map(
                      (value) =>
                          DropdownMenuItem(value: value, child: Text(value)),
                    )
                    .toList(),
                onChanged: (value) => setDialogState(() => course = value!),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Create'),
            ),
          ],
        ),
      ),
    );
    if (result == true && name.text.trim().isNotEmpty) {
      ref.read(campusProvider.notifier).createGroup(name.text.trim(), course);
      setState(() => discover = false);
    }
    name.dispose();
  }
}

class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key, required this.groupId});
  final String groupId;
  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final input = TextEditingController();
  @override
  void dispose() {
    input.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final data = ref.watch(campusProvider);
    final matching = data.groups.where((item) => item.id == widget.groupId);
    if (matching.isEmpty || !matching.first.joined) {
      return const Center(child: Text('Group unavailable'));
    }
    return SafeArea(
      child: Column(
        children: [
          ListTile(
            leading: IconButton(
              icon: const Icon(Icons.arrow_back),
              onPressed: () => context.go('/groups'),
            ),
            title: Text(matching.first.name),
            subtitle: Text(matching.first.course),
            trailing: IconButton(
              tooltip: 'Shared focus timer',
              icon: const Icon(Icons.timer_outlined, color: teal),
              onPressed: () => context.go(
                Uri(
                  path: '/groups/${widget.groupId}/timer',
                  queryParameters: {
                    'course': matching.first.course.replaceAll(' ', ''),
                    'name': matching.first.name,
                  },
                ).toString(),
              ),
            ),
          ),
          const Divider(height: 1),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                const Center(
                  child: Chip(label: Text('Local demo conversation')),
                ),
                for (final message in data.messages[widget.groupId] ?? [])
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: Text(message),
                    ),
                  ),
              ],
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
                    maxLines: 1,
                    decoration: const InputDecoration(
                      hintText: 'Message',
                      border: OutlineInputBorder(),
                      counterText: '',
                    ),
                  ),
                ),
                IconButton(
                  tooltip: 'Send message',
                  icon: const Icon(Icons.send, color: teal),
                  onPressed: () {
                    ref
                        .read(campusProvider.notifier)
                        .sendMessage(widget.groupId, input.text);
                    input.clear();
                  },
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

// ProfileScreen now lives in lib/features/profile/profile_screen.dart (F1).
