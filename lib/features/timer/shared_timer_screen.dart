import 'dart:async';

import 'package:cloud_functions/cloud_functions.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'timer_repository.dart';
import 'timer_state.dart';

/// Wireframe screen 6: shared focus timer for a study group (F6).
/// Gowtham's group screen opens this with the course and group ids.
class SharedTimerScreen extends ConsumerStatefulWidget {
  const SharedTimerScreen({super.key, required this.courseId, required this.groupId, required this.groupName});
  final String courseId;
  final String groupId;
  final String groupName;

  @override
  ConsumerState<SharedTimerScreen> createState() => _SharedTimerScreenState();
}

class _SharedTimerScreenState extends ConsumerState<SharedTimerScreen> {
  Timer? _tick;
  bool _busy = false;
  int _minutes = 25;

  @override
  void initState() {
    super.initState();
    // Repaint every second; the value always comes from server fields.
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  Future<void> _do(String action, {int? durationSec}) async {
    setState(() => _busy = true);
    try {
      await ref.read(timerRepositoryProvider).action(widget.courseId, widget.groupId, action, durationSec: durationSec);
    } on FirebaseFunctionsException catch (e) {
      _toast(e.message ?? 'Could not $action the timer');
    } catch (_) {
      _toast('No connection - try again when you are back online');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _toast(String m) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));
  }

  @override
  Widget build(BuildContext context) {
    final snap = ref.watch(timerProvider((widget.courseId, widget.groupId)));
    return Scaffold(
      appBar: AppBar(title: Text(widget.groupName)),
      body: snap.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Only group members can see this timer.\n$e', textAlign: TextAlign.center)),
        data: (t) => _body(context, t),
      ),
    );
  }

  Widget _body(BuildContext context, TimerSnapshot t) {
    final s = t.state;
    final now = t.serverNow();
    final left = s.remainingSeconds(now);
    final done = s.finished(now) || s.status == 'ended';
    final progress = s.durationSec == 0 ? 0.0 : 1 - left / s.durationSec;
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        children: [
          Text(done ? 'Session complete' : (s.status == 'paused' ? 'Paused for everyone' : 'Shared timer')),
          const SizedBox(height: 24),
          SizedBox(
            width: 220,
            height: 220,
            child: Stack(fit: StackFit.expand, children: [
              CircularProgressIndicator(value: s.isActive ? progress : 0, strokeWidth: 12),
              Center(
                child: Text(s.isActive ? formatRemaining(left) : formatRemaining(_minutes * 60.0),
                    key: const Key('remaining'), style: Theme.of(context).textTheme.displaySmall),
              ),
            ]),
          ),
          const SizedBox(height: 24),
          if (!s.isActive || done) ...[
            Slider(
              value: _minutes.toDouble(),
              min: 5,
              max: 90,
              divisions: 17,
              label: '$_minutes min',
              onChanged: (v) => setState(() => _minutes = v.round()),
            ),
            FilledButton(
              onPressed: _busy ? null : () => _do('start', durationSec: _minutes * 60),
              child: Text('Start $_minutes min for the group'),
            ),
          ] else
            Row(children: [
              Expanded(
                child: FilledButton(
                  onPressed: _busy ? null : () => _do(s.status == 'paused' ? 'resume' : 'pause'),
                  child: Text(s.status == 'paused' ? 'Resume' : 'Pause'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(child: OutlinedButton(onPressed: _busy ? null : () => _do('end'), child: const Text('End'))),
            ]),
          const SizedBox(height: 16),
          if (t.fromCache)
            const Text('Reconnecting... showing the last known timer. It re-syncs from the server automatically.',
                textAlign: TextAlign.center),
          if (s.pauseCount > 0) Text('Paused ${s.pauseCount}x this session', style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }
}
