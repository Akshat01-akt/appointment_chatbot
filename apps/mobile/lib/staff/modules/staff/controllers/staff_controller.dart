import 'package:get/get.dart';

import '../../../../app/core/api.dart';
import '../../../core/permissions.dart';
import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../services/auth_service.dart';

/// Who patients can book with.
class StaffController extends GetxController {
  final items = <StaffMember>[].obs;
  final services = <Service>[].obs;
  final loading = true.obs;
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
      final results = await Future.wait([_repo.staff(), _repo.services()]);
      items.assignAll(results[0] as List<StaffMember>);
      services.assignAll(results[1] as List<Service>);
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  String offered(StaffMember s) {
    final names = services.where((x) => s.serviceIds.contains(x.id)).map((x) => x.name).toList();
    return [s.title, names.isEmpty ? 'No services assigned' : names.join(', ')].whereType<String>().where((x) => x.isNotEmpty).join(' · ');
  }
}
