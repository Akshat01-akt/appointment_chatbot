import 'package:get/get.dart';

import '../modules/booking/bindings/booking_binding.dart';
import '../modules/booking/views/booking_view.dart';
import '../modules/clinic/bindings/clinic_binding.dart';
import '../modules/clinic/views/clinic_view.dart';
import '../modules/shell/bindings/shell_binding.dart';
import '../modules/shell/views/shell_view.dart';
import '../modules/voice/bindings/voice_binding.dart';
import '../modules/voice/views/voice_view.dart';
import 'app_routes.dart';

abstract class AppPages {
  static final pages = [
    GetPage(name: AppRoutes.clinic, page: ClinicView.new, binding: ClinicBinding(), transition: Transition.fadeIn),
    GetPage(name: AppRoutes.shell, page: ShellView.new, binding: ShellBinding(), transition: Transition.fadeIn),
    GetPage(name: AppRoutes.book, page: BookingView.new, binding: BookingBinding(), transition: Transition.rightToLeftWithFade),
    GetPage(name: AppRoutes.voice, page: VoiceView.new, binding: VoiceBinding(), transition: Transition.downToUp),
  ];
}
