import 'package:get/get.dart';

import '../controllers/staff_controller.dart';
import '../controllers/staff_detail_controller.dart';
import '../controllers/staff_form_controller.dart';

class StaffBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(StaffController.new);
}

class StaffFormBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(StaffFormController.new);
}

class StaffDetailBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(StaffDetailController.new);
}
