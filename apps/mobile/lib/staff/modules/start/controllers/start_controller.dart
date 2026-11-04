import 'package:get/get.dart';

import '../../../routes/guards.dart';
import '../../../services/auth_service.dart';

/// The first screen. It waits for the "who am I" check to finish, then sends the person where they belong:
/// log in, join or choose a clinic, or straight into the app if a session was already there.
class StartController extends GetxController {
  final _auth = Get.find<AuthService>();
  Worker? _watch;

  @override
  void onInit() {
    super.onInit();
    if (_auth.ready.value) {
      _go();
    } else {
      _watch = ever(_auth.ready, (done) {
        if (done) _go();
      });
    }
  }

  void _go() => Future.microtask(() => Get.offAllNamed<void>(routeFor(_auth)));

  @override
  void onClose() {
    _watch?.dispose();
    super.onClose();
  }
}
