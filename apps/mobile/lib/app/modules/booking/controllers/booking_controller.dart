import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/api.dart';
import '../../../core/time.dart';
import '../../../data/models/catalog_model.dart';
import '../../../data/models/patient_model.dart';
import '../../../routes/app_routes.dart';
import '../../../services/clinic_service.dart';
import '../../../services/session_service.dart';
import '../../../widgets/slot_pickers.dart';
import '../../auth/views/sign_in_sheet.dart';
import '../../shell/controllers/shell_controller.dart';
import '../views/booked_dialog.dart';

/// The step-by-step booking form: treatment, doctor, day and time, details, confirm.
class BookingController extends GetxController {
  final step = 0.obs;
  final serviceId = RxnString();
  final doctorId = 'any'.obs;
  final day = RxnString();
  final slots = const AsyncValue2<List<Slot>>().obs;
  final start = Rxn<Slot>();
  final consent = false.obs;
  final busy = false.obs;
  final error = RxnString();

  final name = TextEditingController();
  final nameText = ''.obs; // what is typed in the name box, so the Confirm button reacts to typing
  final phone = TextEditingController();

  final _clinic = Get.find<ClinicService>();
  final session = Get.find<SessionService>();

  Catalog? get catalog => _clinic.catalog.value;
  String get zone => _clinic.timeZone;
  late final days = nextDays(zone);

  PatientService? get service => catalog?.services.where((s) => s.id == serviceId.value).firstOrNull;
  List<PatientDoctor> get eligible => serviceId.value == null ? const [] : (catalog?.doctorsFor(serviceId.value!) ?? const []);
  List<PatientDoctor> get pool => doctorId.value == 'any' ? eligible : eligible.where((d) => d.id == doctorId.value).toList();
  bool isOpen(int weekday) => pool.any((d) => d.workingWeekdays.contains(weekday));

  String get doctorLabel => doctorId.value == 'any' ? 'Any available doctor' : (eligible.where((d) => d.id == doctorId.value).firstOrNull?.name ?? '');
  String? get whenLabel => start.value == null ? null : formatDateTime(start.value!.startAt, zone);
  String get fullName => nameText.value.trim().isEmpty ? (session.me.value?.name ?? '') : nameText.value.trim();

  /// Every condition is read first (not chained with &&), so a screen watching this keeps watching all of them,
  /// even while an earlier one is still false.
  bool get ready {
    final hasTime = start.value != null;
    final signedIn = session.signedIn;
    final named = fullName.isNotEmpty;
    final agreed = consent.value;
    final hasService = service != null;
    return hasTime && signedIn && named && agreed && hasService;
  }

  @override
  void onInit() {
    super.onInit();
    // Fill the name from the account once it is known.
    ever(session.me, (me) {
      if (name.text.isEmpty && me?.name != null) name.text = me!.name!;
    });
    if (session.me.value?.name != null) name.text = session.me.value!.name!;
    nameText.value = name.text;
    name.addListener(() => nameText.value = name.text);
  }

  @override
  void onClose() {
    name.dispose();
    phone.dispose();
    super.onClose();
  }

  void goToStep(int i) => step.value = i;

  void pickService(String id) {
    serviceId.value = id;
    doctorId.value = 'any';
    day.value = null;
    start.value = null;
    error.value = null;
    step.value = 1;
  }

  void pickDoctor(String id) {
    doctorId.value = id;
    start.value = null;
    error.value = null;
    step.value = 2;
    final first = days.where((d) => isOpen(d.weekday)).firstOrNull;
    if (first != null) pickDay(first.ymd);
  }

  Future<void> pickDay(String ymd) async {
    day.value = ymd;
    start.value = null;
    slots.value = const AsyncValue2(loading: true);
    try {
      final rows = await _clinic.api.availability(serviceId.value!, ymd, staffId: doctorId.value == 'any' ? null : doctorId.value);
      if (day.value == ymd) slots.value = AsyncValue2(data: rows);
    } on ApiError {
      if (day.value == ymd) slots.value = const AsyncValue2(failed: true);
    }
  }

  void pickSlot(Slot slot) {
    start.value = slot;
    error.value = null;
    step.value = 3;
  }

  Future<void> signIn() => showSignIn();

  Future<void> confirm() async {
    final svc = service;
    final slot = start.value;
    if (svc == null || slot == null || !session.signedIn) return;
    busy.value = true;
    error.value = null;
    try {
      final visit = await _clinic.api.book(
        serviceId: svc.id,
        startAt: slot.startAt,
        name: fullName,
        staffId: doctorId.value == 'any' ? null : doctorId.value,
        phone: phone.text.trim(),
      );
      session.visitsChanged.value++;
      await session.refresh(); // the account now has a name
      await _celebrate(visit);
    } on ApiError catch (e) {
      error.value = _message(e);
      if (e.code == 'slot_unavailable') {
        start.value = null;
        step.value = 2;
        if (day.value != null) await pickDay(day.value!);
      } else if (e.isSignedOut) {
        session.me.value = null;
      }
    } finally {
      busy.value = false;
    }
  }

  String _message(ApiError e) {
    if (e.code == 'slot_unavailable') return 'That time was just taken. Pick another time.';
    if (e.code == 'one_per_day') return 'You already have a visit that day. Pick another day, or change it under My appointments.';
    if (e.isSignedOut) return 'Your sign-in expired. Sign in again to confirm.';
    return switch (e.status) {
      429 => 'Too many attempts. Wait a minute and try again.',
      422 => 'Check your name and that you agreed to be contacted, then try again.',
      0 => e.message,
      _ => "We couldn't book that. Check your connection and try again.",
    };
  }

  Future<void> _celebrate(PatientAppointment visit) async {
    final another = await Get.dialog<bool>(BookedDialog(visit: visit, zone: zone, email: session.me.value?.email ?? ''), barrierDismissible: false);
    if (another == true) {
      startOver();
    } else {
      Get.until((route) => route.settings.name == AppRoutes.shell || route.isFirst);
      Get.find<ShellController>().select(1); // show the appointments tab
    }
  }

  void startOver() {
    step.value = 0;
    serviceId.value = null;
    doctorId.value = 'any';
    day.value = null;
    start.value = null;
    slots.value = const AsyncValue2();
    error.value = null;
  }
}
