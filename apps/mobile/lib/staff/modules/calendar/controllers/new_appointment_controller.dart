import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../../app/core/time.dart';
import '../../../../app/data/models/catalog_model.dart';
import '../../../../app/widgets/slot_pickers.dart';
import '../../../core/validators.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../widgets/forms.dart';
import 'calendar_controller.dart';

/// Booking an appointment for a customer from the app (a phone call, a walk-in).
class NewAppointmentController extends GetxController with FormBusy {
  final loading = true.obs;
  final services = <Service>[].obs;
  final staff = <StaffMember>[].obs;
  final serviceId = RxnString();
  final doctorId = 'any'.obs;
  final day = RxnString();
  final slots = const AsyncValue2<List<Slot>>().obs;
  final chosen = Rxn<Slot>();
  final consent = false.obs;

  final name = TextEditingController();
  final email = TextEditingController();
  final phone = TextEditingController();
  final notes = TextEditingController();

  final _repo = Get.find<ClinicRepository>();
  String zone = 'UTC';
  List<Day> days = const [];

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'name': name, 'email': email});
    _load();
  }

  @override
  void onClose() {
    for (final c in [name, email, phone, notes]) {
      c.dispose();
    }
    super.onClose();
  }

  Future<void> _load() async {
    try {
      final org = await _repo.organization();
      zone = org.timezone;
      days = nextDays(zone, count: 21);
      final all = await Future.wait([_repo.services(), _repo.staff()]);
      services.assignAll((all[0] as List<Service>).where((s) => s.isActive));
      staff.assignAll((all[1] as List<StaffMember>).where((s) => s.isActive));
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  List<StaffMember> get eligible => serviceId.value == null ? const [] : staff.where((s) => s.serviceIds.contains(serviceId.value)).toList();

  void pickService(String? id) {
    serviceId.value = id;
    doctorId.value = 'any';
    chosen.value = null;
    if (day.value != null) pickDay(day.value!);
  }

  void pickDoctor(String id) {
    doctorId.value = id;
    chosen.value = null;
    if (day.value != null) pickDay(day.value!);
  }

  Future<void> pickDay(String ymd) async {
    day.value = ymd;
    chosen.value = null;
    if (serviceId.value == null) return;
    slots.value = const AsyncValue2(loading: true);
    try {
      final rows = await _repo.availability(serviceId.value!, ymd, staffId: doctorId.value == 'any' ? null : doctorId.value);
      if (day.value == ymd) slots.value = AsyncValue2(data: rows);
    } on ApiError {
      if (day.value == ymd) slots.value = const AsyncValue2(failed: true);
    }
  }

  Future<void> save() async {
    fieldErrors.clear();
    if (serviceId.value == null) fieldErrors['service'] = 'Choose a service.';
    if (chosen.value == null) fieldErrors['time'] = 'Pick a day and time.';
    if (name.text.trim().isEmpty) fieldErrors['name'] = "Enter the customer's name.";
    if (email.text.trim().isNotEmpty && validateEmail(email.text) != null) fieldErrors['email'] = 'Enter a valid email address, or leave it empty.';
    if (!consent.value) fieldErrors['consent'] = 'The customer must agree to be contacted about this appointment.';
    if (fieldErrors.isNotEmpty) return;
    final slot = chosen.value!;
    final ok = await run(() async {
      try {
        await _repo.createAppointment(
          serviceId: serviceId.value!,
          startAt: slot.startAt,
          staffId: doctorId.value == 'any' ? slot.staffId : doctorId.value,
          customerName: name.text.trim(),
          email: email.text.trim(),
          phone: phone.text.trim(),
          notes: notes.text.trim(),
          consent: true,
        );
      } on ApiError catch (e) {
        if (e.code == 'slot_unavailable') {
          chosen.value = null;
          if (day.value != null) await pickDay(day.value!);
          throw ApiError(e.status, e.code, 'That time was just taken. Pick another time.');
        }
        rethrow;
      }
    });
    if (ok) {
      if (Get.isRegistered<CalendarController>()) await Get.find<CalendarController>().loadWeek();
      Get.back<void>();
    }
  }
}
