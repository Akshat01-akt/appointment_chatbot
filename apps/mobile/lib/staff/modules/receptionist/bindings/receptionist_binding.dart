import 'package:get/get.dart';

import '../controllers/receptionist_controller.dart';

class ReceptionistBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ReceptionistController.new);
}
