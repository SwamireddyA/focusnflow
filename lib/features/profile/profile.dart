/// One recurring weekly free-time window. weekday: 0 = Monday ... 6 = Sunday.
class AvailabilityWindow {
  const AvailabilityWindow({required this.weekday, required this.startMinute, required this.endMinute});
  final int weekday;
  final int startMinute;
  final int endMinute;

  Map<String, dynamic> toMap() => {'weekday': weekday, 'startMinute': startMinute, 'endMinute': endMinute};

  factory AvailabilityWindow.fromMap(Map<String, dynamic> m) => AvailabilityWindow(
        weekday: (m['weekday'] as num).toInt(),
        startMinute: (m['startMinute'] as num).toInt(),
        endMinute: (m['endMinute'] as num).toInt(),
      );
}

/// The onboarding grid uses 5 parts of the day per weekday.
class DayPart {
  const DayPart(this.label, this.startMinute, this.endMinute);
  final String label;
  final int startMinute;
  final int endMinute;

  static const all = [
    DayPart('Morning', 8 * 60, 12 * 60),
    DayPart('Afternoon', 12 * 60, 17 * 60),
    DayPart('Evening', 17 * 60, 21 * 60),
    DayPart('Night', 21 * 60, 24 * 60),
    DayPart('Late', 24 * 60, 26 * 60), // past midnight, counted on the same weekday
  ];
}

class UserProfile {
  const UserProfile({
    required this.displayName,
    required this.email,
    required this.enrolledCourseIds,
    required this.availability,
    required this.showEmail,
    this.dailyCapHours = 6,
  });

  final String displayName;
  final String email;
  final List<String> enrolledCourseIds;
  final List<AvailabilityWindow> availability;
  final bool showEmail;
  final double dailyCapHours;

  /// Grid cells (weekday, dayPart index) that are selected.
  Set<(int, int)> get selectedCells {
    final out = <(int, int)>{};
    for (final w in availability) {
      for (var i = 0; i < DayPart.all.length; i++) {
        final p = DayPart.all[i];
        if (w.startMinute <= p.startMinute && w.endMinute >= p.endMinute) out.add((w.weekday, i));
      }
    }
    return out;
  }

  static List<AvailabilityWindow> windowsFromCells(Set<(int, int)> cells) {
    final sorted = cells.toList()..sort((a, b) => a.$1 != b.$1 ? a.$1 - b.$1 : a.$2 - b.$2);
    return [
      for (final c in sorted)
        AvailabilityWindow(weekday: c.$1, startMinute: DayPart.all[c.$2].startMinute, endMinute: DayPart.all[c.$2].endMinute),
    ];
  }

  Map<String, dynamic> toMap() => {
        'displayName': displayName,
        'email': email,
        'enrolledCourseIds': enrolledCourseIds,
        'availability': availability.map((w) => w.toMap()).toList(),
        'contactPrefs': {'showEmail': showEmail},
        'plannerSettings': {'dailyCapHours': dailyCapHours},
      };

  factory UserProfile.fromMap(Map<String, dynamic> m) => UserProfile(
        displayName: (m['displayName'] ?? '') as String,
        email: (m['email'] ?? '') as String,
        enrolledCourseIds: List<String>.from(m['enrolledCourseIds'] ?? const []),
        availability: [
          for (final w in (m['availability'] as List? ?? const [])) AvailabilityWindow.fromMap(Map<String, dynamic>.from(w as Map)),
        ],
        showEmail: ((m['contactPrefs'] as Map?)?['showEmail'] ?? false) as bool,
        dailyCapHours: (((m['plannerSettings'] as Map?)?['dailyCapHours'] ?? 6) as num).toDouble(),
      );

  UserProfile copyWith({
    String? displayName,
    List<String>? enrolledCourseIds,
    List<AvailabilityWindow>? availability,
    bool? showEmail,
    double? dailyCapHours,
  }) =>
      UserProfile(
        displayName: displayName ?? this.displayName,
        email: email,
        enrolledCourseIds: enrolledCourseIds ?? this.enrolledCourseIds,
        availability: availability ?? this.availability,
        showEmail: showEmail ?? this.showEmail,
        dailyCapHours: dailyCapHours ?? this.dailyCapHours,
      );
}
