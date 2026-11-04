import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/api.dart';
import '../../../data/models/patient_model.dart';
import '../../../services/clinic_service.dart';
import '../../../services/session_service.dart';
import '../../auth/views/sign_in_sheet.dart';
import '../views/reschedule_sheet.dart';
import 'reschedule_controller.dart';

/// "My appointments": the signed-in patient's visits, with cancel and reschedule.
class AppointmentsController extends GetxController {
  final visits = <PatientAppointment>[].obs;
  final loading = false.obs;
  final error = RxnString();

  final _clinic = Get.find<ClinicService>();
  final session = Get.find<SessionService>();

  List<PatientAppointment> get upcoming => visits.where((v) => v.isConfirmed && v.endAt.isAfter(DateTime.now())).toList()..sort((a, b) => a.startAt.compareTo(b.startAt));
  List<PatientAppointment> get past => visits.where((v) => !upcoming.contains(v)).toList()..sort((a, b) => b.startAt.compareTo(a.startAt));

  String get zone => _clinic.timeZone;

  @override
  void onInit() {
    super.onInit();
    ever(session.visitsChanged, (_) => load());
    ever(session.me, (_) => load());
    load();
  }

  Future<void> load() async {
    if (!session.signedIn) {
      visits.clear();
      return;
    }
    loading.value = true;
    error.value = null;
    try {
      visits.assignAll(await _clinic.api.appointments());
    } on ApiError catch (e) {
      if (e.isSignedOut) {
        session.me.value = null;
      } else {
        error.value = e.message;
      }
    } finally {
      loading.value = false;
    }
  }

  Future<void> signIn() => showSignIn();

  Future<void> signOut() => session.signOut();

  Future<void> cancel(PatientAppointment visit) async {
    final sure = await Get.dialog<bool>(
      AlertDialog(
        title: const Text('Cancel this visit?'),
        content: Text('${visit.serviceName} with ${visit.doctorName}.'),
        actions: [
          TextButton(onPressed: () => Get.back<bool>(result: false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Get.back<bool>(result: true), child: const Text('Cancel visit')),
        ],
      ),
    );
    if (sure != true) return;
    error.value = null;
    try {
      await _clinic.api.cancel(visit.id);
      session.visitsChanged.value++;
    } on ApiError catch (e) {
      error.value = e.message;
    }
  }

  Future<void> reschedule(PatientAppointment visit) async {
    Get.delete<RescheduleController>(force: true);
    Get.put(RescheduleController(visit));
    final moved = await Get.bottomSheet<bool>(const RescheduleSheet(), isScrollControlled: true, backgroundColor: Colors.transparent);
    Get.delete<RescheduleController>(force: true);
    if (moved == true) session.visitsChanged.value++;
  }
}
