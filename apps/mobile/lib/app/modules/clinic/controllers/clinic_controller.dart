import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../../core/api.dart';
import '../../../core/clinic_code.dart';
import '../../../core/server.dart';
import '../../../routes/app_routes.dart';
import '../../../services/clinic_service.dart';
import '../../../services/server_service.dart';
import '../../../services/session_service.dart';
import '../views/scan_sheet.dart';

/// The "find your clinic" screen: type a code or link, or scan the QR code at reception.
class ClinicController extends GetxController {
  final text = TextEditingController();
  final serverField = TextEditingController();
  final error = RxnString();
  final busy = false.obs;

  final _clinic = Get.find<ClinicService>();
  final server = Get.find<ServerService>();

  @override
  void onInit() {
    super.onInit();
    serverField.text = server.origin.value;
  }

  @override
  void onClose() {
    text.dispose();
    serverField.dispose();
    super.onClose();
  }

  Future<void> submit(String input) async {
    final slug = parseClinicSlug(input);
    if (slug == null) {
      error.value = 'Enter the clinic code, or paste the booking link you were given.';
      return;
    }
    // A scanned or pasted booking link carries the server's address too, so no setup is needed once the
    // website is deployed. A typed server address (under "Server address") is used otherwise.
    final fromLink = serverFromLink(input);
    final typed = serverField.text.trim() == server.origin.value ? null : normalizeServer(serverField.text);
    final wanted = fromLink ?? typed;
    if (wanted != null && isLoopback(wanted)) {
      error.value = "That link points to ${Uri.parse(wanted).host}, which only works on the computer it came from. Open the website using your computer's network address (for example http://192.168.1.20:3000) and use that link or QR code, or type the address under Server address.";
      return;
    }
    if (serverField.text.trim().isNotEmpty && fromLink == null && typed == null && serverField.text.trim() != server.origin.value) {
      error.value = 'Enter the server address like http://192.168.1.20:3000.';
      return;
    }
    busy.value = true;
    error.value = null;
    final previous = server.origin.value;
    try {
      if (wanted != null) await server.set(wanted);
      await _clinic.choose(slug); // checks the clinic exists before remembering it
      await Get.find<SessionService>().refresh();
      Get.offAllNamed<void>(AppRoutes.shell);
    } on ApiError catch (e) {
      error.value = e.status == 404
          ? "We couldn't find that clinic. Check the code or link."
          : e.status == 0
              ? server.unreachableMessage()
              : e.message;
      if (e.status == 0 && wanted != null && wanted != previous) await server.set(previous); // keep the address that worked before
      serverField.text = server.origin.value;
    } finally {
      busy.value = false;
    }
  }

  Future<void> scan() async {
    final value = await Get.bottomSheet<String>(const ScanSheet(), isScrollControlled: true, backgroundColor: Colors.transparent);
    if (value != null) {
      text.text = value;
      await submit(value);
    }
  }

  /// Used by the scanner: the first QR/barcode that holds a usable clinic code or link.
  static String? firstClinicValue(BarcodeCapture capture) {
    for (final b in capture.barcodes) {
      final v = b.rawValue;
      if (v != null && parseClinicSlug(v) != null) return v;
    }
    return null;
  }
}
