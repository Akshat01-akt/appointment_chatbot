import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/clinic_time.dart';
import '../../../core/permissions.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

/// One step of "get ready for your first booking".
class SetupStep {
  const SetupStep({required this.title, required this.hint, required this.done, required this.route});

  final String title;
  final String hint;
  final bool done;
  final String route;
}

/// The Overview tab: what is booked today and this week, who is working, and setup progress for new clinics.
class OverviewController extends GetxController {
  final loading = true.obs;
  final error = RxnString();
  final today = 0.obs;
  final thisWeek = 0.obs;
  final activeServices = 0.obs;
  final activeStaff = 0.obs;
  final upcoming = <Appointment>[].obs;
  final setup = <SetupStep>[].obs;
  final zone = 'UTC'.obs;

  final _repo = Get.find<ClinicRepository>();
  final _auth = Get.find<AuthService>();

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
      final now = DateTime.now();
      final monday = clinicWeekStart(now, org.timezone);
      final from = startOf(org.timezone, monday);
      final to = startOf(org.timezone, addClinicDays(monday, 56));
      final nextMonday = startOf(org.timezone, addClinicDays(monday, 7));
      final results = await Future.wait([_repo.appointments(from, to), _repo.services(), _repo.staff()]);
      final confirmed = (results[0] as List<Appointment>).where((a) => a.isConfirmed).toList()..sort((a, b) => a.startAt.compareTo(b.startAt));
      final services = results[1] as List<Service>;
      final staff = results[2] as List<StaffMember>;
      today.value = confirmed.where((a) => sameClinicDay(a.startAt, now, org.timezone)).length;
      thisWeek.value = confirmed.where((a) => a.startAt.isBefore(nextMonday)).length;
      activeServices.value = services.where((s) => s.isActive).length;
      activeStaff.value = staff.where((s) => s.isActive).length;
      upcoming.assignAll(confirmed.where((a) => a.endAt.isAfter(now)).take(6));
      if (_auth.can(Area.services)) await _loadSetup(services, staff);
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> _loadSetup(List<Service> services, List<StaffMember> staff) async {
    final active = staff.where((s) => s.isActive).toList();
    var hours = false;
    for (final s in active.take(10)) {
      if (await _repo.hasHours(s.id)) {
        hours = true;
        break;
      }
    }
    final receptionist = await _repo.receptionist();
    setup.assignAll([
      SetupStep(title: 'Add what patients can book', hint: 'Services with a duration and price.', done: services.any((s) => s.isActive), route: '/services'),
      SetupStep(title: 'Add your doctors', hint: 'The people patients book with.', done: active.isNotEmpty, route: '/staff'),
      SetupStep(title: 'Set working hours', hint: 'Without hours a doctor has no free times to book.', done: hours, route: '/staff'),
      SetupStep(title: 'Publish your receptionist', hint: 'Until then patients cannot open your booking page.', done: receptionist.isPublished, route: '/receptionist'),
    ]);
  }

  int get finished => setup.where((s) => s.done).length;
  bool get setupComplete => setup.isEmpty || finished == setup.length;
}
