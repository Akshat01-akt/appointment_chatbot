import 'package:get/get.dart';

import '../controllers/calendar_controller.dart';
import '../controllers/new_appointment_controller.dart';

class CalendarBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(CalendarController.new);
}

class NewAppointmentBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(NewAppointmentController.new);
}
