import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';

/// Where the API lives. Override with `--dart-define=API_BASE_URL=https://api.example.com`.
/// In development the Android emulator reaches the host machine at 10.0.2.2; everything else uses localhost.
String get apiBaseUrl {
  const fromEnv = String.fromEnvironment('API_BASE_URL');
  if (fromEnv.isNotEmpty) return fromEnv;
  if (!kIsWeb && Platform.isAndroid) return 'http://10.0.2.2:8000';
  return 'http://localhost:8000';
}
