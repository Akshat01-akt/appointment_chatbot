import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/clinic_time.dart';
import '../../../core/permissions.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';
import 'staff_controller.dart';

/// One staff member: their services, specialty, weekly hours and time off. Route argument: the [StaffMember].
class StaffDetailController extends GetxController {
  StaffDetailController([StaffMember? initial]) : member = (initial ?? Get.arguments as StaffMember).obs;

  final Rx<StaffMember> member;

  final services = <Service>[].obs;
  final specialties = <Specialty>[].obs;
  final hours = <WeeklyRule>[].obs;
  final timeOff = <TimeOff>[].obs;
  final zone = 'UTC'.obs;
  final loading = true.obs;
  final saving = false.obs;
  final hoursSaved = false.obs;
  final hoursError = RxnString(); // shown beside the Save hours button, where the person is looking
  final error = RxnString();

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();

  bool get canEdit => _auth.can(Area.staff);

  @override
  void onInit() {
    super.onInit();
    load();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      final org = await _repo.organization();
      zone.value = org.timezone;
      final results = await Future.wait([_repo.services(), _repo.specialties(), _repo.weeklyHours(member.value.id), _repo.timeOff(member.value.id)]);
      services.assignAll(results[0] as List<Service>);
      specialties.assignAll(results[1] as List<Specialty>);
      hours.assignAll(results[2] as List<WeeklyRule>);
      timeOff.assignAll((results[3] as List<TimeOff>)..sort((a, b) => a.startsAt.compareTo(b.startsAt)));
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> _update(Map<String, dynamic> body, StaffMember Function(StaffMember) apply) async {
    error.value = null;
    try {
      await _repo.updateStaff(member.value.id, body);
      member.value = apply(member.value);
      if (Get.isRegistered<StaffController>()) unawaited(Get.find<StaffController>().load());
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<void> toggleService(Service s, bool on) {
    final ids = on ? [...member.value.serviceIds, s.id] : member.value.serviceIds.where((x) => x != s.id).toList();
    return _update({'service_ids': ids}, (m) => _copy(m, serviceIds: ids));
  }

  Future<void> setSpecialty(String? id) => _update({'specialty_id': id}, (m) => _copy(m, specialtyId: id, clearSpecialty: id == null));

  Future<void> setActive(bool active) => _update({'is_active': active}, (m) => _copy(m, isActive: active));

  StaffMember _copy(StaffMember m, {List<String>? serviceIds, String? specialtyId, bool clearSpecialty = false, bool? isActive}) => StaffMember(
        id: m.id,
        name: m.name,
        title: m.title,
        email: m.email,
        isActive: isActive ?? m.isActive,
        serviceIds: serviceIds ?? m.serviceIds,
        specialtyId: clearSpecialty ? null : (specialtyId ?? m.specialtyId),
        qualificationIds: m.qualificationIds,
      );

  Future<void> delete() async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: Text('Delete ${member.value.name}?'),
        content: const Text('They will no longer be bookable. Past appointments are kept.'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Delete')),
        ],
      ),
    );
    if (sure != true) return;
    try {
      await _repo.deleteStaff(member.value.id);
      if (Get.isRegistered<StaffController>()) unawaited(Get.find<StaffController>().load());
      Get.back<void>();
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  // ------------------------------------------------------------------------------ weekly hours

  List<WeeklyRule> rulesFor(int weekday) => hours.where((r) => r.weekday == weekday).toList()..sort((a, b) => a.start.compareTo(b.start));

  void addRange(int weekday) {
    hoursSaved.value = false;
    hoursError.value = null;
    hours.add(WeeklyRule(weekday: weekday, start: '09:00', end: '17:00'));
  }

  void removeRange(WeeklyRule r) {
    hoursSaved.value = false;
    hoursError.value = null;
    hours.remove(r);
  }

  Future<void> pickTime(WeeklyRule r, {required bool start, required BuildContext context}) async {
    final current = (start ? r.start : r.end).split(':');
    final picked = await showTimePicker(context: context, initialTime: TimeOfDay(hour: int.parse(current[0]), minute: int.parse(current[1])));
    if (picked == null) return;
    final value = '${picked.hour.toString().padLeft(2, '0')}:${picked.minute.toString().padLeft(2, '0')}';
    hoursSaved.value = false;
    hoursError.value = null;
    final i = hours.indexOf(r);
    if (i >= 0) hours[i] = start ? r.copyWith(start: value) : r.copyWith(end: value);
  }

  /// A range must end after it starts, and ranges on one day must not overlap. Returns a message, or null if fine.
  String? get hoursProblem {
    for (var d = 0; d < 7; d++) {
      final day = rulesFor(d);
      for (var i = 0; i < day.length; i++) {
        if (day[i].end.compareTo(day[i].start) <= 0) return '${weekdayName(d)}: a range must end after it starts.';
        if (i > 0 && day[i].start.compareTo(day[i - 1].end) < 0) return '${weekdayName(d)}: two ranges overlap.';
      }
    }
    return null;
  }

  Future<void> saveHours() async {
    final problem = hoursProblem;
    if (problem != null) {
      hoursError.value = problem;
      return;
    }
    saving.value = true;
    hoursError.value = null;
    try {
      await _repo.saveWeeklyHours(member.value.id, hours.toList());
      hoursSaved.value = true;
    } on ApiError catch (e) {
      hoursError.value = e.message;
    } finally {
      saving.value = false;
    }
  }

  // ------------------------------------------------------------------------------ time off

  Future<void> addTimeOff(BuildContext context, String? reason) async {
    final range = await showDateRangePicker(context: context, firstDate: DateTime.now().subtract(const Duration(days: 1)), lastDate: DateTime.now().add(const Duration(days: 730)));
    if (range == null) return;
    final from = startOf(zone.value, (year: range.start.year, month: range.start.month, day: range.start.day));
    final to = startOf(zone.value, addClinicDays((year: range.end.year, month: range.end.month, day: range.end.day), 1));
    error.value = null;
    try {
      await _repo.addTimeOff(member.value.id, from, to, (reason == null || reason.trim().isEmpty) ? null : reason.trim());
      timeOff.assignAll(await _repo.timeOff(member.value.id));
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<void> removeTimeOff(TimeOff t) async {
    try {
      await _repo.deleteTimeOff(member.value.id, t.id);
      timeOff.remove(t);
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }
}

String weekdayName(int d) => const ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][d];
