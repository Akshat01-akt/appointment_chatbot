import 'package:flutter/material.dart';
import 'package:get/get.dart';

import 'storage_service.dart';

const _themeKey = 'theme_mode';

/// Light, dark or follow the phone. The choice is remembered.
class ThemeService extends GetxService {
  ThemeService(this._storage);

  final StorageService _storage;

  late final mode = switch (_storage.read(_themeKey)) {
    'light' => ThemeMode.light,
    'dark' => ThemeMode.dark,
    _ => ThemeMode.system,
  }.obs;

  Future<void> set(ThemeMode next) async {
    mode.value = next;
    Get.changeThemeMode(next);
    if (next == ThemeMode.system) {
      await _storage.remove(_themeKey);
    } else {
      await _storage.write(_themeKey, next.name);
    }
  }

  /// Flips between light and dark, based on what is showing now.
  Future<void> toggle() => set(Get.isDarkMode ? ThemeMode.light : ThemeMode.dark);
}
