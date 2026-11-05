import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:get/get.dart';

/// One push message as shown to the person.
class PushNote {
  const PushNote({required this.title, required this.body, this.link = ''});

  final String title;
  final String body;
  final String link;
}

/// Firebase Cloud Messaging behind an interface, so the rest of the app (and the tests) never touch Firebase.
abstract class PushGateway {
  /// Starts Firebase and asks for permission to show notifications. False when refused or unavailable.
  Future<bool> init();

  Future<String?> token();

  Stream<String> get onTokenRefresh;

  /// Messages that arrive while the app is open (the phone shows none by itself).
  Stream<PushNote> get onForeground;
}

class FirebasePush implements PushGateway {
  @override
  Future<bool> init() async {
    try {
      if (Firebase.apps.isEmpty) {
        await Firebase.initializeApp(); // reads android/app/google-services.json
      }
      final settings = await FirebaseMessaging.instance.requestPermission();
      return settings.authorizationStatus == AuthorizationStatus.authorized ||
          settings.authorizationStatus == AuthorizationStatus.provisional;
    } catch (_) {
      return false; // no Firebase configured on this build, or the phone has no Google services
    }
  }

  // getToken / onTokenRefresh are marked deprecated in favour of installation ids (FID); the server sends to
  // classic registration tokens, which these still return.
  @override
  // ignore: deprecated_member_use
  Future<String?> token() => FirebaseMessaging.instance.getToken();

  @override
  Stream<String> get onTokenRefresh =>
      // ignore: deprecated_member_use
      FirebaseMessaging.instance.onTokenRefresh;

  @override
  Stream<PushNote> get onForeground => FirebaseMessaging.onMessage.map(
    (m) => PushNote(
      title: m.notification?.title ?? '',
      body: m.notification?.body ?? '',
      link: m.data['link'] as String? ?? '',
    ),
  );
}

typedef DeviceCall = Future<void> Function(String token, String platform);

/// Keeps this phone's push address registered with the server for whoever is signed in, and passes on
/// messages that arrive while the app is open. Push is optional: if it cannot start, nothing else changes.
class PushService extends GetxService {
  PushService(this._gateway);

  final PushGateway _gateway;

  /// The newest message that arrived while the app was open (screens refresh their counts when it changes).
  final latest = Rxn<PushNote>();
  final enabled = false.obs;

  String? _token;
  DeviceCall? _register;
  var _started = false;
  StreamSubscription<String>? _refresh;
  StreamSubscription<PushNote>? _foreground;

  String get platform =>
      defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android';

  Future<bool> _start() async {
    if (_started) return enabled.value;
    _started = true;
    enabled.value = await _gateway.init();
    if (!enabled.value) return false;
    _token = await _gateway.token();
    _refresh = _gateway.onTokenRefresh.listen((t) {
      _token = t;
      unawaited(_send());
    });
    _foreground = _gateway.onForeground.listen((n) => latest.value = n);
    return true;
  }

  /// Tell the server about this phone for the signed-in person. [register] is the call for that kind of person.
  Future<void> register(DeviceCall register) async {
    _register = register;
    if (await _start()) await _send();
  }

  Future<void> _send() async {
    final token = _token;
    final call = _register;
    if (token == null || call == null) return;
    try {
      await call(token, platform);
    } catch (_) {
      // Offline or the server is busy: the next sign-in or token refresh tries again.
    }
  }

  /// Stop pushes for the person who is signing out (best effort; they are signed out here either way).
  Future<void> unregister(DeviceCall remove) async {
    final token = _token;
    _register = null;
    if (token == null) return;
    try {
      await remove(token, platform);
    } catch (_) {
      // Signed out anyway.
    }
  }

  @override
  void onClose() {
    _refresh?.cancel();
    _foreground?.cancel();
    super.onClose();
  }
}
