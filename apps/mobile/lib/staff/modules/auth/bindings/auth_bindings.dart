import 'package:get/get.dart';

import '../controllers/choose_clinic_controller.dart';
import '../controllers/forgot_controller.dart';
import '../controllers/invitation_controller.dart';
import '../controllers/login_controller.dart';
import '../controllers/register_controller.dart';
import '../controllers/reset_controller.dart';
import '../controllers/verify_controller.dart';

class LoginBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(LoginController.new);
}

class RegisterBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(RegisterController.new);
}

class ForgotBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ForgotController.new);
}

class ResetBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ResetController.new);
}

class VerifyBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(VerifyController.new);
}

class InvitationBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(InvitationController.new);
}

class ChooseClinicBinding extends Bindings {
  @override
  void dependencies() => Get.lazyPut(ChooseClinicController.new);
}
