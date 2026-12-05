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
  Reference get directory => FirebaseStorage.instance.ref('syllabi/${widget.uid}');

  @override
  void initState() { super.initState(); refresh(); }

  Future<void> refresh() async {
    try {
      final result = await directory.listAll();
      if (mounted) setState(() { files = result.items; loading = false; error = null; });
    } catch (_) {
      if (mounted) setState(() { loading = false; error = 'Could not load files. Check your connection.'; });
    }
  }

  Future<void> upload() async {
    final picked = await FilePicker.pickFile(type: FileType.custom, allowedExtensions: ['pdf']);
    if (picked == null || !mounted) return;
    final file = picked;
    final name = file.name.replaceAll(RegExp(r'[^A-Za-z0-9._-]'), '_');
    try {
      final size = await file.length();
      if (size == null || size >= 10 * 1024 * 1024) {
        if (mounted) setState(() => error = 'Choose a PDF smaller than 10 MB.');
        return;
      }
      final bytes = await file.readAsBytes();
      if (bytes.length >= 10 * 1024 * 1024) throw StateError('File is too large');
      final task = directory.child('${DateTime.now().microsecondsSinceEpoch}_$name')
          .putData(bytes, SettableMetadata(contentType: 'application/pdf'));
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
      final path = await FilePicker.saveFile(dialogTitle: 'Save syllabus', fileName: file.name, bytes: bytes, mimeType: 'application/pdf');
      if (mounted && path != null) ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Syllabus saved.')));
    } catch (_) {
      if (mounted) setState(() => error = 'Download failed. Please try again.');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Private syllabi')),
    floatingActionButton: FloatingActionButton(onPressed: progress == null ? upload : null,
      tooltip: 'Upload PDF', child: const Icon(Icons.upload_file)),
    body: ListView(padding: const EdgeInsets.all(16), children: [
      const Text('PDF files are private to your account. Maximum size: 10 MB.'),
      if (progress != null) LinearProgressIndicator(value: progress),
      if (error != null) Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
      if (loading) const Center(child: CircularProgressIndicator()),
      if (!loading && files.isEmpty) const Text('No syllabi uploaded yet.'),
      for (final file in files) ListTile(title: Text(file.name),
        trailing: IconButton(tooltip: 'Download', icon: const Icon(Icons.download), onPressed: () => download(file))),
    ]),
  );
}
