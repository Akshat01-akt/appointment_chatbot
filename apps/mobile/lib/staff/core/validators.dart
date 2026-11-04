import '../../app/core/api.dart';
import '../../app/core/time.dart';

final _email = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]{2,}$');

/// Same rules as the API: a plausible email, and a password of at least 12 characters.
String? validateEmail(String value) => _email.hasMatch(value.trim()) ? null : 'Enter a valid email address.';

const minPasswordLength = 12;
String? validatePassword(String value) => value.length >= minPasswordLength ? null : 'Use at least $minPasswordLength characters.';

String? validateRequired(String value, String message) => value.trim().isEmpty ? message : null;

String? validateCode(String value) => RegExp(r'^\d{6}$').hasMatch(value.trim()) ? null : 'Enter the 6-digit code.';

/// True for a time zone name the app knows (for example Asia/Kolkata or UTC).
bool isKnownTimeZone(String name) => isKnownZone(name.trim());

/// Turns anything thrown by an API call into something a person can read.
String describeError(Object error) => error is ApiError ? error.message : 'Something went wrong. Try again.';

/// The invitation email carries a link like `https://.../accept-invitation?token=abc...`. People may paste the
/// whole link or just the token; both work.
String? parseInvitationToken(String input) {
  final text = input.trim();
  if (text.isEmpty) return null;
  final fromLink = RegExp(r'[?&]token=([A-Za-z0-9_\-.~%]+)').firstMatch(text)?.group(1);
  final candidate = Uri.decodeComponent(fromLink ?? text);
  return RegExp(r'^[A-Za-z0-9_\-.~]{10,200}$').hasMatch(candidate) ? candidate : null;
}
