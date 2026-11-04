import 'package:get/get.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/api.dart';
import '../../../data/models/contact_model.dart';
import '../../../services/clinic_service.dart';

/// The clinic's phone, email, address and opening hours.
class ContactController extends GetxController {
  final info = Rxn<ContactInfo>();
  final loading = true.obs;
  final error = RxnString();

  final _clinic = Get.find<ClinicService>();

  @override
  void onInit() {
    super.onInit();
    load();
  }

  Future<void> load() async {
    loading.value = true;
    error.value = null;
    try {
      info.value = await _clinic.api.contact();
    } on ApiError catch (e) {
      error.value = e.message;
    } finally {
      loading.value = false;
    }
  }

  Future<void> open(Uri uri) async {
    try {
      await launchUrl(uri);
    } catch (_) {
      error.value = "Couldn't open that on this phone.";
    }
  }

  Future<void> call(String phone) => open(Uri(scheme: 'tel', path: phone));

  Future<void> email(String address) => open(Uri(scheme: 'mailto', path: address));
}
