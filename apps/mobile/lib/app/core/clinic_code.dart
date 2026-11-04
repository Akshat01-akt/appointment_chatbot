/// Pulls the clinic's slug out of whatever the patient gave us: a bare code (`glow`),
/// a booking link (`https://example.com/book/glow`) or a link with a trailing path or query.
/// Returns null when nothing usable is there.
String? parseClinicSlug(String input) {
  final text = input.trim();
  if (text.isEmpty) return null;
  final fromLink = RegExp(r'/book/([A-Za-z0-9][A-Za-z0-9_-]*)').firstMatch(text);
  final candidate = fromLink?.group(1) ?? text;
  final valid = RegExp(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$');
  return valid.hasMatch(candidate) ? candidate.toLowerCase() : null;
}
