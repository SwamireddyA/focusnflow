/// Pure input checks shared by the sign-in and profile screens (unit tested).
class Validators {
  static final _email = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  /// Only campus accounts may sign up. Security rules enforce the same check.
  static String? campusEmail(String? value) {
    final v = (value ?? '').trim().toLowerCase();
    if (v.isEmpty) return 'Enter your campus email';
    if (!_email.hasMatch(v)) return 'That is not a valid email';
    if (!v.endsWith('.edu')) return 'Use your .edu email to sign up';
    return null;
  }

  static String? password(String? value) {
    final v = value ?? '';
    if (v.length < 8) return 'Use at least 8 characters';
    if (!v.contains(RegExp(r'[0-9]'))) return 'Include at least one number';
    return null;
  }

  static String? displayName(String? value) {
    final v = (value ?? '').trim();
    if (v.isEmpty) return 'Enter your name';
    if (v.length > 60) return 'Keep it under 60 characters';
    return null;
  }
}
