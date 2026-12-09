import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:focusnflow/features/auth/auth_gate.dart';
import 'package:focusnflow/features/auth/auth_repository.dart';
import 'package:focusnflow/main.dart';
import 'package:focusnflow/features/campus/campus_screens.dart';
import 'package:focusnflow/features/planner/plan_screen.dart';
import 'package:focusnflow/features/planner/task_item.dart';

void main() {
  test('resource suggestion uses the next task and falls back for unknown courses', () {
    final now = DateTime(2026, 12, 5);
    TaskItem task(String title, String course, int days) => TaskItem(id: title,
      title: title, courseId: course, dueAt: now.add(Duration(days: days)), estHours: 1, difficulty: 2);
    expect(recommendedResource([task('Essay draft', 'CSC1', 1), task('Calculus', 'MATH1', 3)], now)['name'],
      'GSU Writing Studio');
    expect(recommendedResource([task('Calculus', 'MATH1', 3)], now)['name'],
      'GSU Learning and Tutoring Center');
    expect(recommendedResource([task('Code', 'CSC1', 3)], now)['name'],
      'GSU Computer Science research guide');
    expect(recommendedResource([task('Old', 'MATH1', -1)], now)['name'],
      'GSU Library study resources');
  });
  test('group ranking uses upcoming private tasks and deprioritizes full groups', () {
    final now = DateTime(2026, 12, 5);
    final tasks = [TaskItem(id: 't', title: 'Flutter widgets', courseId: 'CSC1',
      dueAt: now.add(const Duration(days: 2)), estHours: 1, difficulty: 2)];
    final match = {'name': 'Flutter builders', 'memberIds': ['other'], 'maxSize': 4};
    final generic = {'name': 'Study group', 'memberIds': ['other'], 'maxSize': 4};
    final full = {'name': 'Flutter builders', 'memberIds': ['other'], 'maxSize': 1};
    expect(groupRecommendationScore(match, tasks, 'CSC1', 'me', now),
      greaterThan(groupRecommendationScore(generic, tasks, 'CSC1', 'me', now)));
    expect(groupRecommendationScore(full, tasks, 'CSC1', 'me', now), lessThan(0));
    expect(groupMatchesUpcomingTask(match, tasks, 'CSC2', now), isFalse);
  });
  test('group discovery prioritizes enrolled courses by upcoming tasks', () {
    final now = DateTime(2026, 12, 5);
    TaskItem task(String id, String course, int days) => TaskItem(id: id, title: id,
        courseId: course, dueAt: now.add(Duration(days: days)), estHours: 1, difficulty: 2);
    final courses = ['CSC3', 'CSC1', 'CSC2'];
    final ranked = prioritizeCourses(courses, [task('later', 'CSC1', 5),
      task('soon', 'CSC2', 1), task('old', 'CSC3', -1), task('other', 'OTHER', 1)], now);
    expect(ranked, ['CSC2', 'CSC1', 'CSC3']);
    expect(courses, ['CSC3', 'CSC1', 'CSC2']);
  });
  test('room suggestions prioritize selected amenities and exclude unreliable rooms', () {
    final now = DateTime(2026, 12, 5, 12);
    Map<String, dynamic> room(String id, List<String> amenities, DateTime report, int occupied) =>
        {'id': id, 'amenities': amenities, 'lastReport': report, 'occupancy': occupied, 'capacity': 5};
    final candidates = [room('a', [], now, 1), room('b', ['Quiet'], now, 1),
      room('stale', ['Quiet'], now.subtract(const Duration(minutes: 16)), 1),
      room('full', ['Quiet'], now, 5), room('invalid', ['Quiet'], now, -1)];
    expect(rankSuggestedRooms(candidates, now, 'Quiet').map((r) => r['id']).toList(), ['b', 'a']);
    expect(rankSuggestedRooms(candidates, now, null).map((r) => r['id']).toList(), ['a', 'b']);
  });
  test('live room labels distinguish unknown, stale, full and available', () {
    final now = DateTime(2026, 12, 5, 12);
    expect(roomAvailability(occupancy: null, capacity: 10, lastReport: null, now: now), 'Unknown');
    expect(roomAvailability(occupancy: 2, capacity: 10, lastReport: now.subtract(const Duration(minutes: 16)), now: now), 'Stale');
    expect(roomAvailability(occupancy: 10, capacity: 10, lastReport: now, now: now), 'Full');
    expect(roomAvailability(occupancy: 2, capacity: 10, lastReport: now, now: now), 'Available');
    expect(roomAvailability(occupancy: -1, capacity: 10, lastReport: now, now: now), 'Unknown');
    expect(roomAvailability(occupancy: 2, capacity: 0, lastReport: now, now: now), 'Unknown');
    expect(roomAvailability(occupancy: 2, capacity: 10, lastReport: now.add(const Duration(seconds: 1)), now: now), 'Available');
    expect(roomAvailability(occupancy: 2, capacity: 10, lastReport: now.add(const Duration(minutes: 3)), now: now), 'Unknown');
  });
  test('room freshness distinguishes available, full, stale and unknown', () {
    final now = DateTime(2026, 11, 28, 12);
    const amenities = {'Quiet'};
    expect(
      StudyRoom('a', 'A', 'B', 10, 6, amenities, now).statusAt(now),
      RoomStatus.available,
    );
    expect(
      StudyRoom('b', 'B', 'B', 10, 10, amenities, now).statusAt(now),
      RoomStatus.full,
    );
    expect(
      StudyRoom(
        'c',
        'C',
        'B',
        10,
        6,
        amenities,
        now.subtract(const Duration(minutes: 16)),
      ).statusAt(now),
      RoomStatus.stale,
    );
    expect(
      const StudyRoom('d', 'D', 'B', 10, null, amenities, null).statusAt(now),
      RoomStatus.unknown,
    );
  });

  test('demo store blocks full-room and full-group joins', () {
    final container = ProviderContainer();
    addTearDown(container.dispose);
    final store = container.read(campusProvider.notifier);
    expect(store.toggleCheckIn('aderhold'), isFalse);
    expect(store.toggleCheckIn('library'), isTrue);
    expect(store.toggleCheckIn('library'), isTrue);
    expect(store.joinGroup('flutter'), isFalse);
    expect(store.joinGroup('systems'), isTrue);
  });

  testWidgets('four tabs navigate to spaces and groups', (tester) async {
    // No Firebase in widget tests: skip the sign-in gate and act signed out.
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          authGateEnabledProvider.overrideWithValue(false),
          authStateProvider.overrideWith((ref) => Stream.value(null)),
        ],
        child: const FocusNFlowApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('This week'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.place_outlined).first);
    await tester.pumpAndSettle();
    expect(find.text('Sign in to view study spaces.'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.groups_outlined).first);
    await tester.pumpAndSettle();
    expect(find.text('Sign in to view groups.'), findsOneWidget);
  });
}
