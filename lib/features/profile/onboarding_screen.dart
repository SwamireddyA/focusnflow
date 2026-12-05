import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/validators.dart';
import '../auth/auth_repository.dart';
import 'profile.dart';
import 'profile_repository.dart';

const kCourseOptions = ['CSC6360', 'CSC6520', 'CSC6850', 'MATH6010'];
const kWeekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/// Wireframe screen 2 (also reused from Profile to edit availability).
/// Collects course, availability and contact preferences (F1).
class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key, this.existing});
  final UserProfile? existing;

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  final _form = GlobalKey<FormState>();
  late final TextEditingController _name;
  late Set<String> _courses;
  late Set<(int, int)> _cells;
  late bool _showEmail;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    final p = widget.existing;
    _name = TextEditingController(text: p?.displayName ?? '');
    _courses = {...?p?.enrolledCourseIds};
    _cells = p?.selectedCells ?? <(int, int)>{};
    _showEmail = p?.showEmail ?? false;
  }

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    if (_courses.isEmpty) {
      setState(() => _error = 'Pick at least one course');
      return;
    }
    if (_cells.isEmpty) {
      setState(() => _error = 'Mark at least one free time so the planner can work');
      return;
    }
    final user = ref.read(authRepositoryProvider).currentUser!;
    final profile = UserProfile(
      displayName: _name.text.trim(),
      email: user.email!,
      enrolledCourseIds: _courses.toList()..sort(),
      availability: UserProfile.windowsFromCells(_cells),
      showEmail: _showEmail,
      dailyCapHours: widget.existing?.dailyCapHours ?? 6,
    );
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(profileRepositoryProvider).save(user.uid, profile);
      if (mounted && widget.existing != null) Navigator.of(context).pop();
    } catch (e) {
      if (mounted) setState(() => _error = 'Could not save: $e');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(title: Text(widget.existing == null ? 'Set up your profile' : 'Edit profile')),
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            TextFormField(
              controller: _name,
              decoration: const InputDecoration(labelText: 'Your name'),
              validator: Validators.displayName,
            ),
            const SizedBox(height: 16),
            Text('Your courses', style: Theme.of(context).textTheme.titleMedium),
            Wrap(spacing: 8, children: [
              for (final c in kCourseOptions)
                FilterChip(
                  label: Text(c),
                  selected: _courses.contains(c),
                  onSelected: (v) => setState(() => v ? _courses.add(c) : _courses.remove(c)),
                ),
            ]),
            const SizedBox(height: 16),
            Text('When are you free?', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Table(
              defaultVerticalAlignment: TableCellVerticalAlignment.middle,
              children: [
                TableRow(children: [
                  const SizedBox(),
                  for (final d in kWeekdays) Center(child: Text(d, style: const TextStyle(fontSize: 12))),
                ]),
                for (var part = 0; part < DayPart.all.length; part++)
                  TableRow(children: [
                    Text(DayPart.all[part].label, style: const TextStyle(fontSize: 12)),
                    for (var day = 0; day < 7; day++)
                      Padding(
                        padding: const EdgeInsets.all(2),
                        child: InkWell(
                          key: Key('cell-$day-$part'),
                          onTap: () => setState(() =>
                              _cells.contains((day, part)) ? _cells.remove((day, part)) : _cells.add((day, part))),
                          child: Container(
                            height: 28,
                            decoration: BoxDecoration(
                              color: _cells.contains((day, part)) ? scheme.primary : scheme.surfaceContainerHighest,
                              borderRadius: BorderRadius.circular(4),
                            ),
                          ),
                        ),
                      ),
                  ]),
              ],
            ),
            const SizedBox(height: 16),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Show my email to group members'),
              value: _showEmail,
              onChanged: (v) => setState(() => _showEmail = v),
            ),
            if (_error != null) Text(_error!, style: TextStyle(color: scheme.error)),
            const SizedBox(height: 8),
            FilledButton(
              onPressed: _saving ? null : _save,
              child: _saving ? const CircularProgressIndicator() : const Text('Save'),
            ),
          ],
        ),
      ),
    );
  }
}
