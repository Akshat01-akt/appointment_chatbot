import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../../app/core/time.dart';
import '../../../../app/data/models/catalog_model.dart';
import '../../../../app/widgets/slot_pickers.dart';
import '../../../core/clinic_time.dart';
import '../../../core/permissions.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';
import '../views/appointment_sheet.dart';

typedef ClinicDate = ({int year, int month, int day});

/// The Calendar tab: one week at a time as a strip of days, and the chosen day's appointments underneath.
class CalendarController extends GetxController {
  final loading = true.obs;
  final error = RxnString();
  final zone = 'UTC'.obs;
  final weekStart = Rxn<ClinicDate>();
  final selected = Rxn<ClinicDate>();
  final staffFilter = 'all'.obs;
  final appointments = <Appointment>[].obs;
  final staff = <StaffMember>[].obs;

  final _repo = Get.find<ClinicRepository>();
  final auth = Get.find<AuthService>();

  bool get canEdit => auth.can(Area.appointments);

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
      staff.assignAll(await _repo.staff());
      final today = clinicDate(DateTime.now(), org.timezone);
      weekStart.value ??= clinicWeekStart(DateTime.now(), org.timezone);
      selected.value ??= today;
      await loadWeek();
    } on ApiError catch (e) {
      error.value = e.message;
      loading.value = false;
    }
  }

  Future<void> loadWeek() async {
    final start = weekStart.value;
    if (start == null) return;
    loading.value = true;
    error.value = null;
    try {
      final rows = await _repo.appointments(startOf(zone.value, start), startOf(zone.value, addClinicDays(start, 7)));
      appointments.assignAll(rows.where((a) => a.status != 'cancelled'));
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  List<ClinicDate> get weekDays => [for (var i = 0; i < 7; i++) addClinicDays(weekStart.value!, i)];

  bool isToday(ClinicDate d) => d == clinicDate(DateTime.now(), zone.value);

  List<Appointment> get visible => appointments.where((a) => staffFilter.value == 'all' || a.staffId == staffFilter.value).toList();

  List<Appointment> forDay(ClinicDate d) => visible.where((a) => clinicDate(a.startAt, zone.value) == d).toList()..sort((a, b) => a.startAt.compareTo(b.startAt));

  List<Appointment> get selectedDay => selected.value == null ? const [] : forDay(selected.value!);

  void selectDay(ClinicDate d) => selected.value = d;

  Future<void> shiftWeek(int weeks) async {
    weekStart.value = addClinicDays(weekStart.value!, 7 * weeks);
    selected.value = weekStart.value;
    await loadWeek();
  }

  Future<void> goToday() async {
    final now = DateTime.now();
    weekStart.value = clinicWeekStart(now, zone.value);
    selected.value = clinicDate(now, zone.value);
    await loadWeek();
  }

  void setStaff(String id) => staffFilter.value = id;

  Future<void> open(Appointment a) async {
    Get.delete<AppointmentSheetController>(force: true);
    Get.put(AppointmentSheetController(a, zone.value, canEdit: canEdit));
    final changed = await Get.bottomSheet<bool>(const AppointmentSheet(), isScrollControlled: true, backgroundColor: Colors.transparent);
    Get.delete<AppointmentSheetController>(force: true);
    if (changed == true) await loadWeek();
  }
}

/// One appointment's detail sheet: who, what, when, and (for roles that may) move or cancel it.
class AppointmentSheetController extends GetxController {
  AppointmentSheetController(this.appointment, this.zone, {required this.canEdit});

  final Appointment appointment;
  final String zone;
  final bool canEdit;

  final moving = false.obs; // showing the time picker
  final day = RxnString();
  final slots = const AsyncValue2<List<Slot>>().obs;
  final chosen = Rxn<Slot>();
  final busy = false.obs;
  final error = RxnString();

  final _repo = Get.find<ClinicRepository>();
  late final days = nextDays(zone);

  void startMoving() {
    moving.value = true;
    error.value = null;
  }

  Future<void> pickDay(String ymd) async {
    day.value = ymd;
    chosen.value = null;
    slots.value = const AsyncValue2(loading: true);
    try {
      final rows = await _repo.availability(appointment.serviceId, ymd, staffId: appointment.staffId);
      if (day.value == ymd) slots.value = AsyncValue2(data: rows);
    } on ApiError {
      if (day.value == ymd) slots.value = const AsyncValue2(failed: true);
    }
  }

  Future<void> confirmMove() async {
    final slot = chosen.value;
    if (slot == null) return;
    busy.value = true;
    error.value = null;
    try {
      await _repo.rescheduleAppointment(appointment.id, slot.startAt, staffId: appointment.staffId);
      Get.back<bool>(result: true);
    } on ApiError catch (e) {
      error.value = e.code == 'slot_unavailable' ? 'That time was just taken. Pick another time.' : e.message;
      if (e.code == 'slot_unavailable' && day.value != null) await pickDay(day.value!);
    } finally {
      busy.value = false;
    }
  }

  Future<void> cancel() async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: const Text('Cancel this appointment?'),
        content: Text('${appointment.customerName}, ${appointment.serviceName} with ${appointment.staffName}. The customer is told by email if they have one.'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Cancel appointment')),
        ],
      ),
    );
    if (sure != true) return;
    busy.value = true;
    error.value = null;
    try {
      await _repo.cancelAppointment(appointment.id);
      Get.back<bool>(result: true);
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      busy.value = false;
    }
  }
}
