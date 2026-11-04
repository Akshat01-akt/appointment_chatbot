import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import 'app/app.dart';
import 'app/core/api.dart';
import 'app/core/time.dart';
import 'app/services/clinic_service.dart';
import 'app/services/server_service.dart';
import 'app/services/session_service.dart';
import 'app/services/storage_service.dart';
import 'app/services/theme_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  initTimeZones();
  await initServices();
  runApp(const PatientApp());
}

/// Long-lived objects every screen shares. Tests call this with their own storage and client.
Future<void> initServices({ApiClient? client, StorageService? storage}) async {
  final store = Get.put(storage ?? await StorageService.create(), permanent: true);
  final api = Get.put(client ?? await ApiClient.create(), permanent: true);
  Get.put(ThemeService(store), permanent: true);
  Get.put(ServerService(api, store), permanent: true);
  final clinic = Get.put(ClinicService(api, store), permanent: true);
  Get.put(SessionService(clinic), permanent: true);
  if (clinic.hasClinic) unawaited(Get.find<SessionService>().refresh()); // screens fill in when the answer arrives
}
