import 'package:get/get.dart';

import '../controllers/conversation_controller.dart';
import '../controllers/inbox_controller.dart';

class InboxBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(InboxController.new);
}

class ConversationBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ConversationController.new);
}
