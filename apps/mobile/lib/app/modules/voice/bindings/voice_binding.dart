import 'package:get/get.dart';

import '../../../services/voice_engine.dart';
import '../controllers/voice_controller.dart';

class VoiceBinding extends Bindings {
  @override
  void dependencies() {
    if (!Get.isRegistered<VoiceEngine>()) Get.put<VoiceEngine>(DeviceVoice(), permanent: true);
    Get.lazyPut(VoiceController.new);
  }
}
