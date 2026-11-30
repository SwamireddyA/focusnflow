import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import 'task_item.dart';

/// Wireframe screen 5 (as a bottom sheet). Returns the new task or null.
Future<TaskItem?> showTaskEditor(BuildContext context,
    {required List<String> courses, required List<TaskItem> existing}) {
  return showModalBottomSheet<TaskItem>(
    context: context,
    isScrollControlled: true,
    builder: (_) => Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: _TaskEditor(courses: courses, existing: existing),
    ),
  );
}

class _TaskEditor extends StatefulWidget {
  const _TaskEditor({required this.courses, required this.existing});
  final List<String> courses;
  final List<TaskItem> existing;

  @override
  State<_TaskEditor> createState() => _TaskEditorState();
}

class _TaskEditorState extends State<_TaskEditor> {
  final _form = GlobalKey<FormState>();
  final _title = TextEditingController();
  final _hours = TextEditingController();
  late String _course = widget.courses.isNotEmpty ? widget.courses.first : 'General';
  DateTime _due = DateTime.now().add(const Duration(days: 3));
  int _difficulty = 3;
  String? _prerequisite;

  @override
  void dispose() {
    _title.dispose();
    _hours.dispose();
    super.dispose();
  }

  Future<void> _pickDue() async {
    final date = await showDatePicker(
      context: context,
      initialDate: _due,
      firstDate: DateTime.now(),
      lastDate: DateTime.now().add(const Duration(days: 120)),
    );
    if (date == null || !mounted) return;
    final time = await showTimePicker(context: context, initialTime: const TimeOfDay(hour: 23, minute: 59));
    if (time == null) return;
    setState(() => _due = DateTime(date.year, date.month, date.day, time.hour, time.minute));
  }

  void _save() {
    if (!_form.currentState!.validate()) return;
    if (!_due.isAfter(DateTime.now())) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Due date must be in the future')));
      return;
    }
    final hours = double.tryParse(_hours.text.trim());
    Navigator.of(context).pop(TaskItem(
      id: '',
      title: _title.text.trim(),
      courseId: _course,
      dueAt: _due,
      estHours: hours,
      difficulty: _difficulty,
      prerequisiteIds: [if (_prerequisite != null) _prerequisite!],
    ));
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _form,
      child: ListView(
        shrinkWrap: true,
        padding: const EdgeInsets.all(16),
        children: [
          Text('New task', style: Theme.of(context).textTheme.titleLarge),
          TextFormField(
            controller: _title,
            decoration: const InputDecoration(labelText: 'Title'),
            validator: (v) => (v ?? '').trim().isEmpty
                ? 'Enter a title'
                : (v!.length > 120 ? 'Keep it under 120 characters' : null),
          ),
          DropdownButtonFormField<String>(
            initialValue: _course,
            decoration: const InputDecoration(labelText: 'Course'),
            items: [for (final c in {...widget.courses, _course}) DropdownMenuItem(value: c, child: Text(c))],
            onChanged: (v) => setState(() => _course = v!),
          ),
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Due'),
            subtitle: Text(DateFormat('EEE MMM d, h:mm a').format(_due)),
            trailing: const Icon(Icons.edit_calendar),
            onTap: _pickDue,
          ),
          TextFormField(
            controller: _hours,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: const InputDecoration(
              labelText: 'Your estimate (hours)',
              helperText: 'Leave blank and the planner estimates from difficulty',
            ),
            validator: (v) {
              if ((v ?? '').trim().isEmpty) return null;
              final h = double.tryParse(v!.trim());
              if (h == null || h <= 0 || h > 40) return 'Enter 0.5 to 40 hours';
              return null;
            },
          ),
          const SizedBox(height: 12),
          Text('Difficulty: $_difficulty'),
          Slider(
            value: _difficulty.toDouble(),
            min: 1,
            max: 5,
            divisions: 4,
            label: '$_difficulty',
            onChanged: (v) => setState(() => _difficulty = v.round()),
          ),
          DropdownButtonFormField<String?>(
            initialValue: _prerequisite,
            decoration: const InputDecoration(labelText: 'Must finish first (optional)'),
            items: [
              const DropdownMenuItem<String?>(value: null, child: Text('None')),
              for (final t in widget.existing) DropdownMenuItem<String?>(value: t.id, child: Text(t.title)),
            ],
            onChanged: (v) => setState(() => _prerequisite = v),
          ),
          const SizedBox(height: 16),
          FilledButton(onPressed: _save, child: const Text('Save task')),
        ],
      ),
    );
  }
}
