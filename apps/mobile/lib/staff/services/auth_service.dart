import 'package:get/get.dart';

import '../../app/core/api.dart';
import '../../app/services/storage_service.dart';
import '../core/permissions.dart';
import '../data/models/auth_models.dart';
import '../data/providers/staff_api.dart';

const _orgKey = 'staff_organization_id';

/// Who is signed in, which clinic they are acting in, and what their role allows there.
/// The session itself is the cookie the API sets; this service keeps what the app needs to route and to hide
/// what a role may not do.
class AuthService extends GetxService {
  AuthService(this.api, this._storage) {
    api.onSessionEnded = _sessionEnded;
  }

  final StaffApi api;
  final StorageService _storage;

  final me = Rxn<Me>();
  final active = Rxn<Membership>();
  final ready = false.obs; // the first "who am I" check has finished

  bool get signedIn => me.value != null;
  StaffUser? get user => me.value?.user;
  bool get emailVerified => user?.emailVerified ?? false;
  Role? get role => active.value?.role;
  List<Membership> get memberships => me.value?.memberships ?? const [];
  bool can(Area area) => canWrite(role, area);

  /// Whether the role holds a permission (use for what a screen may show, not just what it may change).
  bool has(Permission permission) => hasPermission(role, permission);

  /// True when the person must pick a clinic (several, none chosen yet).
  bool get needsClinicChoice => signedIn && memberships.length > 1 && active.value == null;
  bool get hasNoClinic => signedIn && memberships.isEmpty;

  /// Asks the API who this is. No session (401) means signed out; a network failure keeps the last answer.
  Future<void> refresh() async {
    try {
      final data = await api.me();
      _apply(Me.fromJson(data! as Map<String, dynamic>));
    } on ApiError catch (e) {
      if (e.isSignedOut) _clear();
      // Offline or server trouble: keep what we knew.
    } finally {
      ready.value = true;
    }
  }

  void _apply(Me next) {
    me.value = next;
    final saved = _storage.read(_orgKey);
    Membership? pick;
    if (next.memberships.length == 1) {
      pick = next.memberships.first;
    } else {
      pick = next.memberships.where((m) => m.organizationId == (active.value?.organizationId ?? saved)).firstOrNull;
    }
    _setActive(pick);
  }

  void _setActive(Membership? m) {
    active.value = m;
    api.useOrganization(m?.organizationId);
  }

  Future<void> selectClinic(Membership m) async {
    await _storage.write(_orgKey, m.organizationId);
    _setActive(m);
  }

  Future<void> signIn(String email, String password) async {
    await api.login(email, password);
    await refresh();
  }

  Future<void> register({required String email, required String password, required String fullName, String? organizationName, required String timezone}) async {
    await api.register(email: email, password: password, fullName: fullName, organizationName: organizationName, timezone: timezone);
    await refresh();
  }

  /// Runs while the session still works, before signing out (stops push messages to this phone).
  Future<void> Function()? beforeSignOut;

  Future<void> signOut() async {
    try {
      await beforeSignOut?.call();
    } catch (_) {
      // Never stops a sign-out.
    }
    try {
      await api.logout();
    } catch (_) {
      // Signed out here either way.
    }
    _clear();
  }

  void _clear() {
    me.value = null;
    _setActive(null);
  }

  /// The server ended the session (it expired, or was revoked): sign out here and go to the sign-in screen.
  void _sessionEnded() {
    if (!signedIn) return;
    _clear();
    onSignedOut?.call();
  }

  /// Set by the app to navigate when a session ends in the middle of use.
  void Function()? onSignedOut;
}
