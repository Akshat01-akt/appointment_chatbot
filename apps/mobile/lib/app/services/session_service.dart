import 'package:get/get.dart';

import '../data/models/patient_model.dart';
import 'clinic_service.dart';

/// Who is signed in (by email code) at the current clinic.
class SessionService extends GetxService {
  SessionService(this._clinic);

  final ClinicService _clinic;

  final me = Rxn<PatientMe>();
  final checking = false.obs;

  /// Bumped whenever a visit is booked, moved or cancelled, so the appointments tab reloads.
  final visitsChanged = 0.obs;

  bool get signedIn => me.value != null;

  /// Runs while the session still works, before signing out (stops push messages to this phone).
  Future<void> Function()? beforeSignOut;

  Future<void> refresh() async {
    if (!_clinic.hasClinic) return;
    checking.value = true;
    try {
      me.value = await _clinic.api.me();
    } catch (_) {
      // Offline: keep what we knew.
    } finally {
      checking.value = false;
    }
  }

  Future<void> signOut() async {
    try {
      await beforeSignOut?.call();
    } catch (_) {
      // Never stops a sign-out.
    }
    try {
      await _clinic.api.logout();
    } catch (_) {
      // The cookie is cleared server-side when possible; either way we are signed out here.
    }
    me.value = null;
    visitsChanged.value++;
  }
}
