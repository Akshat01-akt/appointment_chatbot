import 'package:get/get.dart';

import '../../calendar/controllers/calendar_controller.dart';
import '../../inbox/controllers/inbox_controller.dart';
import '../../overview/controllers/overview_controller.dart';
import '../controllers/shell_controller.dart';

/// The shell and the tabs it hosts live and die together.
class ShellBinding extends Bindings {
  @override
  void dependencies() {
    Get.lazyPut(ShellController.new);
    Get.lazyPut(OverviewController.new);
    Get.lazyPut(CalendarController.new);
    Get.lazyPut(InboxController.new);
  }
}
