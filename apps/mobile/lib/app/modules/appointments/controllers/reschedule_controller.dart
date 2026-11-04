import 'package:get/get.dart';

import '../../../core/api.dart';
import '../../../core/time.dart';
import '../../../data/models/catalog_model.dart';
import '../../../data/models/patient_model.dart';
import '../../../services/clinic_service.dart';
import '../../../widgets/slot_pickers.dart';

/// Picking a new day and time for one visit. The visit being moved does not block its own old time.
class RescheduleController extends GetxController {
  RescheduleController(this.visit);

  final PatientAppointment visit;

  final day = RxnString();
  final slots = const AsyncValue2<List<Slot>>().obs;
  final chosen = Rxn<Slot>();
  final busy = false.obs;
  final error = RxnString();

  final _clinic = Get.find<ClinicService>();

  String get zone => _clinic.timeZone;
  late final days = nextDays(zone);

  bool isOpen(int weekday) {
    final doctor = _clinic.catalog.value?.doctors.where((d) => d.id == visit.staffId).firstOrNull;
    return doctor == null || doctor.workingWeekdays.contains(weekday);
  }

  Future<void> pickDay(String ymd) async {
    day.value = ymd;
    chosen.value = null;
    slots.value = const AsyncValue2(loading: true);
    try {
      final rows = await _clinic.api.availability(visit.serviceId, ymd, staffId: visit.staffId, movingId: visit.id);
      if (day.value == ymd) slots.value = AsyncValue2(data: rows);
    } on ApiError {
      if (day.value == ymd) slots.value = const AsyncValue2(failed: true);
    }
  }

  Future<void> confirm() async {
    final slot = chosen.value;
    if (slot == null) return;
    busy.value = true;
    error.value = null;
    try {
      await _clinic.api.reschedule(visit.id, slot.startAt, staffId: slot.staffId);
      Get.back<bool>(result: true);
    } on ApiError catch (e) {
      error.value = e.code == 'slot_unavailable' ? 'That time was just taken. Pick another time.' : e.message;
      if (e.code == 'slot_unavailable' && day.value != null) await pickDay(day.value!);
    } finally {
      busy.value = false;
    }
  }
}
