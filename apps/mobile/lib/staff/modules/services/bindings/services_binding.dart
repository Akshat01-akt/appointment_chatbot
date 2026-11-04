import 'package:get/get.dart';

import '../controllers/service_form_controller.dart';
import '../controllers/services_controller.dart';

class ServicesBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ServicesController.new);
}

class ServiceFormBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ServiceFormController.new);
}
