/// Client view of the server-authoritative timer (pure, unit tested).
///
/// Mirrors functions/timer_logic.py. The phone never counts time on its own:
/// it computes remaining time from the server's fields and its estimate of
/// server "now" (local clock + measured offset). A device that reconnects
/// after being offline gets the right answer immediately.
class SharedTimerState {
  const SharedTimerState({
    required this.status,
    required this.durationSec,
    required this.startedAt,
    required this.pausedAt,
    required this.pausedTotalSec,
    required this.pauseCount,
    required this.version,
    required this.updatedBy,
  });

  final String status; // idle | running | paused | ended
  final int durationSec;
  final double? startedAt; // server epoch seconds
  final double? pausedAt;
  final double pausedTotalSec;
  final int pauseCount;
  final int version;
  final String? updatedBy;

  static const idle = SharedTimerState(
      status: 'idle', durationSec: 0, startedAt: null, pausedAt: null,
      pausedTotalSec: 0, pauseCount: 0, version: 0, updatedBy: null);

  bool get isActive => status == 'running' || status == 'paused';

  factory SharedTimerState.fromMap(Map<String, dynamic>? m) {
    if (m == null) return idle;
    return SharedTimerState(
      status: (m['status'] ?? 'idle') as String,
      durationSec: ((m['durationSec'] ?? 0) as num).toInt(),
      startedAt: (m['startedAt'] as num?)?.toDouble(),
      pausedAt: (m['pausedAt'] as num?)?.toDouble(),
      pausedTotalSec: ((m['pausedTotalSec'] ?? 0) as num).toDouble(),
      pauseCount: ((m['pauseCount'] ?? 0) as num).toInt(),
      version: ((m['version'] ?? 0) as num).toInt(),
      updatedBy: m['updatedBy'] as String?,
    );
  }

  /// [serverNow] is server time in epoch seconds.
  double remainingSeconds(double serverNow) {
    if (!isActive || startedAt == null) return 0;
    final pausedNow = status == 'paused' && pausedAt != null ? serverNow - pausedAt! : 0.0;
    final elapsed = serverNow - startedAt! - pausedTotalSec - pausedNow;
    final left = durationSec - elapsed;
    return left < 0 ? 0 : left;
  }

  /// True when a running timer has reached zero (UI shows "done").
  bool finished(double serverNow) => status == 'running' && remainingSeconds(serverNow) <= 0;
}

/// mm:ss text for the ring.
String formatRemaining(double seconds) {
  final s = seconds.ceil();
  final m = s ~/ 60;
  final r = s % 60;
  return '${m.toString().padLeft(2, '0')}:${r.toString().padLeft(2, '0')}';
}
