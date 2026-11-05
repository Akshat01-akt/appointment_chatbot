import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import 'app.dart';
import 'app/core/api.dart';
import 'app/core/time.dart';
import 'app/services/clinic_service.dart';
import 'app/services/push_service.dart';
import 'app/services/server_service.dart';
import 'app/services/session_service.dart';
import 'app/services/storage_service.dart';
import 'app/services/theme_service.dart';
import 'entry/entry.dart';
import 'staff/data/providers/clinic_repository.dart';
import 'staff/data/providers/staff_api.dart';
import 'staff/services/auth_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  initTimeZones();
  await initServices();
  runApp(const ReceptionistApp());
}

/// Long-lived objects both sides of the app share. Tests call this with their own storage and client.
Future<void> initServices({ApiClient? client, StorageService? storage}) async {
  final store = Get.put(storage ?? await StorageService.create(), permanent: true);
  final http = Get.put(client ?? await ApiClient.create(), permanent: true);
  Get.put(ThemeService(store), permanent: true);
  Get.put(ServerService(http, store), permanent: true);
  final mode = Get.put(ModeService(store), permanent: true);

  // Patient side.
  final clinic = Get.put(ClinicService(http, store), permanent: true);
  Get.put(SessionService(clinic), permanent: true);
  if (mode.mode == AppMode.patient && clinic.hasClinic) unawaited(Get.find<SessionService>().refresh()); // screens fill in when the answer arrives

  // Staff side. The start screen waits for this check, so a slow server never leaves a blank splash.
  final api = Get.put(StaffApi(http), permanent: true);
  Get.put(ClinicRepository(api), permanent: true);
  final auth = Get.put(AuthService(api, store), permanent: true);
  if (mode.mode == AppMode.staff) unawaited(auth.refresh());

  connectPush(
    PushService(FirebasePush()),
    session: Get.find<SessionService>(),
    clinic: clinic,
    auth: auth,
    repo: Get.find<ClinicRepository>(),
  );
}

/// Registers this phone for push messages whenever someone signs in (patient or staff), and forgets it on
/// sign out. Push is optional: if it cannot start, the rest of the app is unaffected.
void connectPush(PushService push, {required SessionService session, required ClinicService clinic, required AuthService auth, required ClinicRepository repo}) {
  Get.put(push, permanent: true);
  ever(session.me, (me) {
    if (me != null) unawaited(push.register(clinic.api.registerDevice));
  });
  session.beforeSignOut = () => push.unregister(clinic.api.removeDevice);
  ever(auth.active, (m) {
    if (m != null) unawaited(push.register(repo.registerDevice));
  });
  auth.beforeSignOut = () => push.unregister(repo.removeDevice);
  // Someone already signed in when the app starts: register as soon as that is known.
  if (session.signedIn) unawaited(push.register(clinic.api.registerDevice));
  if (auth.active.value != null) unawaited(push.register(repo.registerDevice));
}
