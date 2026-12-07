import '../../core/firebase_services.dart';
import 'package:file_picker/file_picker.dart';
import 'package:firebase_storage/firebase_storage.dart';
import 'package:flutter/material.dart';

class SyllabiScreen extends StatefulWidget {
  const SyllabiScreen({super.key, required this.uid});
  final String uid;
  @override
  State<SyllabiScreen> createState() => _SyllabiScreenState();
}

class _SyllabiScreenState extends State<SyllabiScreen> {
  double? progress;
  bool loading = true;
  String? error;
  List<Reference> files = [];
  Reference get directory => appStorage.ref('syllabi/${widget.uid}');
  Reference get imageDirectory => appStorage.ref('study_images/${widget.uid}');

  @override
  void initState() { super.initState(); refresh(); }

  Future<void> refresh() async {
    try {
      final results = await Future.wait([directory.listAll(), imageDirectory.listAll()]);
      if (mounted) setState(() { files = results.expand((result) => result.items).toList(); loading = false; error = null; });
    } catch (_) {
      if (mounted) setState(() { loading = false; error = 'Could not load files. Check your connection.'; });
    }
  }

  Future<void> upload() async {
    final picked = await FilePicker.pickFile(type: FileType.custom, allowedExtensions: ['pdf', 'jpg', 'jpeg', 'png']);
    if (picked == null || !mounted) return;
    final file = picked;
    final name = file.name.replaceAll(RegExp(r'[^A-Za-z0-9._-]'), '_');
    final extension = name.split('.').last.toLowerCase();
    final mimeType = switch (extension) {
      'pdf' => 'application/pdf',
      'jpg' || 'jpeg' => 'image/jpeg',
      'png' => 'image/png',
      _ => null,
    };
    if (mimeType == null) {
      setState(() => error = 'Choose a PDF, JPEG or PNG file.');
      return;
    }
    try {
      final size = await file.length();
      if (size == null || size <= 0 || size >= 10 * 1024 * 1024) {
        if (mounted) setState(() => error = 'Choose a non-empty file smaller than 10 MB.');
        return;
      }
      final bytes = await file.readAsBytes();
      if (bytes.length >= 10 * 1024 * 1024) throw StateError('File is too large');
      final target = mimeType == 'application/pdf' ? directory : imageDirectory;
      final task = target.child('${DateTime.now().microsecondsSinceEpoch}_$name')
          .putData(bytes, SettableMetadata(contentType: mimeType));
      final subscription = task.snapshotEvents.listen((s) {
        if (mounted) setState(() => progress = s.totalBytes == 0 ? 0 : s.bytesTransferred / s.totalBytes);
      });
      try { await task; } finally { await subscription.cancel(); }
      if (mounted) setState(() => progress = null);
      await refresh();
    } catch (_) {
      if (mounted) setState(() { progress = null; error = 'Upload failed. Please try again.'; });
    }
  }

  Future<void> download(Reference file) async {
    try {
      final bytes = await file.getData(10 * 1024 * 1024);
      if (bytes == null) throw StateError('File unavailable');
      final mimeType = file.fullPath.startsWith('study_images/')
          ? (file.name.toLowerCase().endsWith('.png') ? 'image/png' : 'image/jpeg')
          : 'application/pdf';
      final path = await FilePicker.saveFile(dialogTitle: 'Save file', fileName: file.name, bytes: bytes, mimeType: mimeType);
      if (mounted && path != null) ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('File saved.')));
    } catch (_) {
      if (mounted) setState(() => error = 'Download failed. Please try again.');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Private study files')),
    floatingActionButton: FloatingActionButton(onPressed: progress == null ? upload : null,
      tooltip: 'Upload study file', child: const Icon(Icons.upload_file)),
    body: ListView(padding: const EdgeInsets.all(16), children: [
      const Text('PDF, JPEG and PNG files are private to your account. Each file must be smaller than 10 MB.'),
      if (progress != null) LinearProgressIndicator(value: progress),
      if (error != null) Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
      if (loading) const Center(child: CircularProgressIndicator()),
      if (!loading && files.isEmpty) const Text('No study files uploaded yet.'),
      for (final file in files) ListTile(title: Text(file.name),
        trailing: IconButton(tooltip: 'Download', icon: const Icon(Icons.download), onPressed: () => download(file))),
    ]),
  );
}
