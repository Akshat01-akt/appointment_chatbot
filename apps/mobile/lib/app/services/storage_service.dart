import 'package:get/get.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Small key-value storage on the phone: the chosen clinic, the theme and the saved Maya chat.
class StorageService extends GetxService {
  StorageService(this._prefs);

  final SharedPreferences _prefs;

  static Future<StorageService> create() async => StorageService(await SharedPreferences.getInstance());

  String? read(String key) => _prefs.getString(key);

  Future<void> write(String key, String value) => _prefs.setString(key, value);

  Future<void> remove(String key) => _prefs.remove(key);
}
