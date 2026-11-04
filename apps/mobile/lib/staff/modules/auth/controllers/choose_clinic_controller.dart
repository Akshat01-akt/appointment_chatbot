import 'package:get/get.dart';

import '../../../data/models/auth_models.dart';
import '../../../routes/staff_routes.dart';
import '../../../services/auth_service.dart';

/// For people who belong to several clinics: pick the one to work in. They can change it later from the menu.
class ChooseClinicController extends GetxController {
  final _auth = Get.find<AuthService>();

  List<Membership> get memberships => _auth.memberships;

  Future<void> choose(Membership m) async {
    await _auth.selectClinic(m);
    Get.offAllNamed<void>(StaffRoutes.home);
  }

  Future<void> signOut() async {
    await _auth.signOut();
    Get.offAllNamed<void>(StaffRoutes.login);
  }
}
