import 'package:get/get.dart';

import '../../appointments/controllers/appointments_controller.dart';
import '../../contact/controllers/contact_controller.dart';
import '../../home/controllers/home_controller.dart';
import '../controllers/shell_controller.dart';

/// The shell and the three tabs it hosts live and die together.
class ShellBinding extends Bindings {
  @override
  void dependencies() {
    Get.lazyPut(ShellController.new);
    Get.lazyPut(HomeController.new);
    Get.lazyPut(AppointmentsController.new);
    Get.lazyPut(ContactController.new);
  }
}
