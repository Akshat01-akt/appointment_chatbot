import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import 'app/core/api.dart';
import 'app/core/time.dart';
import 'app/services/server_service.dart';
import 'app/services/storage_service.dart';
import 'app/services/theme_service.dart';
import 'staff/app.dart';
import 'staff/data/providers/clinic_repository.dart';
import 'staff/data/providers/staff_api.dart';
import 'staff/services/auth_service.dart';

/// The clinic staff app (owners, admins, doctors, receptionists). Run with:
/// `flutter run -t lib/main_staff.dart`. The patient app is `lib/main.dart`.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  initTimeZones();
  await initStaffServices();
  runApp(const StaffApp());
}

/// Long-lived objects every staff screen shares. Tests call this with their own storage and client.
Future<AuthService> initStaffServices({ApiClient? client, StorageService? storage}) async {
  final store = Get.put(storage ?? await StorageService.create(), permanent: true);
  final http = Get.put(client ?? await ApiClient.create(), permanent: true);
  Get.put(ThemeService(store), permanent: true);
  Get.put(ServerService(http, store), permanent: true);
  final api = Get.put(StaffApi(http), permanent: true);
  Get.put(ClinicRepository(api), permanent: true);
  final auth = Get.put(AuthService(api, store), permanent: true);
  // Is there already a session? (the cookie is kept on the phone.) The start screen waits for the answer, so a
  // slow or unreachable server never leaves the phone showing a blank splash.
  unawaited(auth.refresh());
  return auth;
}
