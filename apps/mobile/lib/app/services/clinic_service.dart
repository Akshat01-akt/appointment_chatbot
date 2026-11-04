import 'package:get/get.dart';

import '../core/api.dart';
import '../data/models/catalog_model.dart';
import '../data/providers/patient_api.dart';
import 'storage_service.dart';

const _slugKey = 'clinic_slug';

/// The clinic this phone is booking with, plus its catalog (services, doctors, time zone).
/// Every patient call goes through [api], which is scoped to the clinic's slug.
class ClinicService extends GetxService {
  ClinicService(this._client, this._storage);

  final ApiClient _client;
  final StorageService _storage;

  final slug = RxnString();
  final catalog = Rxn<Catalog>();
  final catalogError = RxnString();
  final greeting = 'Hi! How can I help you today?'.obs;

  @override
  void onInit() {
    super.onInit();
    slug.value = _storage.read(_slugKey);
    if (slug.value != null) loadCatalog();
  }

  bool get hasClinic => slug.value != null;

  PatientApi get api => PatientApi(_client, slug.value ?? (throw StateError('No clinic chosen')));

  String get timeZone => catalog.value?.timezone ?? 'Asia/Kolkata';

  /// Checks the clinic exists, then remembers it. Throws [ApiError] (404 for an unknown clinic).
  Future<void> choose(String newSlug) async {
    final found = await PatientApi(_client, newSlug).catalog();
    await _storage.write(_slugKey, newSlug);
    slug.value = newSlug;
    catalog.value = found;
    catalogError.value = null;
    _loadGreeting();
  }

  Future<void> forget() async {
    await _storage.remove(_slugKey);
    slug.value = null;
    catalog.value = null;
  }

  Future<void> loadCatalog() async {
    try {
      catalog.value = await api.catalog();
      catalogError.value = null;
      _loadGreeting();
    } on ApiError catch (e) {
      catalogError.value = e.message;
    }
  }

  Future<void> _loadGreeting() async {
    try {
      greeting.value = await api.greeting();
    } catch (_) {
      // The default greeting is fine.
    }
  }
}
