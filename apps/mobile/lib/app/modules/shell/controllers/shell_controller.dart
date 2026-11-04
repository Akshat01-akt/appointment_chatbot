import 'package:get/get.dart';

import '../../../routes/app_routes.dart';
import '../../../services/clinic_service.dart';
import '../../../services/session_service.dart';
import '../../../services/theme_service.dart';

/// The frame around the three tabs.
class ShellController extends GetxController {
  final tab = 0.obs;

  final _clinic = Get.find<ClinicService>();
  final _theme = Get.find<ThemeService>();

  String get clinicName => _clinic.catalog.value?.clinicName ?? ' ';

  void select(int index) => tab.value = index;

  void toggleTheme() => _theme.toggle();

  Future<void> changeClinic() async {
    await Get.find<SessionService>().signOut();
    await _clinic.forget();
    Get.offAllNamed<void>(AppRoutes.clinic);
  }
}
