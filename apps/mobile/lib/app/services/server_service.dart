import 'package:get/get.dart';

import '../core/api.dart';
import '../core/config.dart';
import '../core/server.dart';
import 'storage_service.dart';

const _serverKey = 'server_origin';

/// Which server the app talks to. Before a clinic is deployed that is your computer on the local network
/// (for example `http://192.168.1.20:3000`); afterwards it is the clinic's website. The address is remembered,
/// and the patient app also reads it from the QR code or link it scans.
class ServerService extends GetxService {
  ServerService(this._client, this._storage);

  final ApiClient _client;
  final StorageService _storage;

  final origin = ''.obs;

  /// True once a server was chosen (typed, scanned, or built in with `--dart-define=API_BASE_URL`). Until then the
  /// address shown is only a guess, so the screens open the Server address section for the person to fill in.
  final configured = false.obs;

  @override
  void onInit() {
    super.onInit();
    final saved = _storage.read(_serverKey);
    origin.value = saved ?? apiBaseUrl;
    configured.value = saved != null || const String.fromEnvironment('API_BASE_URL').isNotEmpty;
    _client.useOrigin(origin.value);
  }

  /// The address as a person typed it, checked and cleaned. Null if it is not an address.
  String? check(String input) => normalizeServer(input);

  Future<void> set(String address) async {
    final clean = normalizeServer(address);
    if (clean == null) throw ArgumentError('Not a server address: $address');
    origin.value = clean;
    configured.value = true;
    _client.useOrigin(clean);
    await _storage.write(_serverKey, clean);
  }

  /// What to tell a person when the app cannot reach [origin].
  String unreachableMessage() => isLoopback(origin.value)
      ? "This app is pointed at ${origin.value}, which only means something on the computer itself. Enter your computer's network address (for example http://192.168.1.20:3000) under Server address."
      : 'Could not reach ${origin.value}. Check the server address, and that your phone can reach it (for example, the same Wi-Fi).';
}
