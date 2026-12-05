import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:focusnflow/features/auth/auth_gate.dart';
import 'package:focusnflow/features/auth/auth_repository.dart';
import 'package:focusnflow/main.dart';

void main() {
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
    expect(find.text('Study spaces'), findsOneWidget);
    expect(find.text('Library North 3F'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.groups_outlined).first);
    await tester.pumpAndSettle();
    expect(find.text('Study groups'), findsOneWidget);
  });
}
