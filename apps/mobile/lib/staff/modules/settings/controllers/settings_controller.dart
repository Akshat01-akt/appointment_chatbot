import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../core/validators.dart';
import '../../../data/models/auth_models.dart';
import '../../../data/models/workspace_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../routes/staff_routes.dart';
import '../../../services/auth_service.dart';

/// Settings: the clinic's business details, the team, and locations. Each section shows only what the role
/// may read, and offers changes only to roles that may make them.
class SettingsController extends GetxController {
  final org = Rxn<Organization>();
  final members = <Member>[].obs;
  final locations = <ClinicLocation>[].obs;
  final loading = true.obs;
  final error = RxnString();
  final notice = RxnString();
  final inviteRole = Role.receptionist.obs;

  final bizName = TextEditingController();
  final bizZone = TextEditingController();
  final bizIndustry = TextEditingController();
  final inviteEmail = TextEditingController();
  final locName = TextEditingController();
  final locAddress = TextEditingController();

  final _repo = Get.find<ClinicRepository>();
  final auth = Get.find<AuthService>();

  bool get canEditBusiness => auth.can(Area.organization);
  bool get canSeeTeam => auth.has(Permission.membersRead);
  bool get canInvite => auth.can(Area.members);
  bool get canEditLocations => auth.can(Area.locations);
  List<Role> get inviteRoles => assignableRoles(auth.role);

  @override
  void onInit() {
    super.onInit();
    if (inviteRoles.isNotEmpty && !inviteRoles.contains(inviteRole.value)) inviteRole.value = inviteRoles.last;
    load();
  }

  @override
  void onClose() {
    for (final c in [bizName, bizZone, bizIndustry, inviteEmail, locName, locAddress]) {
      c.dispose();
    }
    super.onClose();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      final o = await _repo.organization();
      if (isClosed) return; // the screen was left before the answer came; its text fields are gone
      org.value = o;
      bizName.text = o.name;
      bizZone.text = o.timezone;
      bizIndustry.text = o.industry ?? '';
      final places = await _repo.locations();
      final team = canSeeTeam ? await _repo.members() : null;
      if (isClosed) return;
      locations.assignAll(places);
      if (team != null) members.assignAll(team);
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<bool> _act(Future<void> Function() action, {String? success}) async {
    error.value = null;
    notice.value = null;
    try {
      await action();
      if (success != null) notice.value = success;
      return true;
    } on ApiError catch (e) {
      error.value = e.message;
      return false;
    }
  }

  Future<void> saveBusiness() async {
    if (bizName.text.trim().length < 2) {
      error.value = 'Enter the business name.';
      return;
    }
    if (!isKnownTimeZone(bizZone.text.trim())) {
      error.value = 'Use a time zone like Asia/Kolkata.';
      return;
    }
    final ok = await _act(() => _repo.updateOrganization(name: bizName.text.trim(), timezone: bizZone.text.trim(), industry: bizIndustry.text.trim()), success: 'Changes saved.');
    if (ok) await auth.refresh(); // the clinic name shows in the header
  }

  Future<void> sendInvite() async {
    final problem = validateEmail(inviteEmail.text);
    if (problem != null) {
      error.value = problem;
      return;
    }
    final email = inviteEmail.text.trim();
    final ok = await _act(() => _repo.invite(email, inviteRole.value.api), success: 'Invitation sent to $email.');
    if (ok) inviteEmail.clear();
  }

  bool canChangeRole(Member m) => m.userId != auth.user?.id && canAssign(auth.role, m.role);

  Future<void> changeRole(Member m, Role role) async {
    final ok = await _act(() => _repo.changeRole(m.userId, role.api), success: '${m.fullName} is now ${role.label}.');
    if (ok) members.assignAll(await _repo.members());
  }

  Future<void> addLocation() async {
    if (locName.text.trim().isEmpty) {
      error.value = 'Enter a name for the location.';
      return;
    }
    final ok = await _act(() => _repo.addLocation(name: locName.text.trim(), address: locAddress.text.trim(), timezone: org.value?.timezone ?? 'Asia/Kolkata'), success: 'Location added.');
    if (ok) {
      locName.clear();
      locAddress.clear();
      locations.assignAll(await _repo.locations());
    }
  }

  Future<void> deleteLocation(ClinicLocation l) async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: Text('Delete ${l.name}?'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Delete')),
        ],
      ),
    );
    if (sure != true) return;
    final ok = await _act(() => _repo.deleteLocation(l.id));
    if (ok) locations.assignAll(await _repo.locations());
  }

  Future<void> openVerify() async {
    await Get.toNamed<void>(StaffRoutes.verifyEmail);
  }
}
