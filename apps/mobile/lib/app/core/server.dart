/// Turns what a person typed or scanned into a server address like `http://192.168.1.20:3000`.
/// Accepts a full link (`https://clinic.example.com/book/glow`) or just an address (`192.168.1.20:3000`,
/// `clinic.example.com`). Returns null when there is no usable address.
String? normalizeServer(String input) {
  var text = input.trim();
  if (text.isEmpty) return null;
  // A booking link or any URL: keep only scheme, host and port.
  final link = RegExp(r'^(https?)://([^/\s?#]+)', caseSensitive: false).firstMatch(text);
  if (link != null) {
    text = '${link.group(1)!.toLowerCase()}://${link.group(2)}';
  } else if (RegExp(r'^[A-Za-z0-9.\-]+(:\d{1,5})?(/.*)?$').hasMatch(text) && (text.contains('.') || text.contains(':') || text.startsWith('localhost'))) {
    final hostPort = text.split('/').first;
    // A bare address with no scheme: plain http for a private or local address, https for a public name.
    text = '${_isPrivateOrLocal(hostPort) ? 'http' : 'https'}://$hostPort';
  } else {
    return null;
  }
  final uri = Uri.tryParse(text);
  if (uri == null || uri.host.isEmpty) return null;
  return text;
}

/// The address of a link the app reads a server from: a real URL, not a bare clinic code. Null for a bare code.
String? serverFromLink(String input) {
  final text = input.trim();
  if (!RegExp(r'^https?://', caseSensitive: false).hasMatch(text)) return null;
  return normalizeServer(text);
}

/// True for an address that only means something on the computer it is typed on (`localhost`, `127.0.0.1`).
/// On a phone, that is the phone itself, so the app cannot reach anything there.
bool isLoopback(String origin) {
  final host = Uri.tryParse(origin)?.host.toLowerCase() ?? '';
  return host == 'localhost' || host == '::1' || host == '[::1]' || host.startsWith('127.') || host == '0.0.0.0';
}

bool _isPrivateOrLocal(String hostPort) {
  final host = hostPort.split(':').first.toLowerCase();
  if (host == 'localhost') return true;
  final parts = host.split('.');
  if (parts.length != 4 || parts.any((p) => int.tryParse(p) == null)) return false;
  final a = int.parse(parts[0]);
  final b = int.parse(parts[1]);
  return a == 10 || a == 127 || (a == 192 && b == 168) || (a == 172 && b >= 16 && b <= 31);
}
