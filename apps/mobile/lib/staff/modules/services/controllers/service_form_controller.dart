import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../data/models/clinic_models.dart';
import '../../../data/providers/clinic_repository.dart';
import '../../../widgets/forms.dart';
import 'services_controller.dart';

/// Add or edit one service. Pass a [Service] as the route argument to edit it.
class ServiceFormController extends GetxController with FormBusy {
  final Service? service = Get.arguments is Service ? Get.arguments as Service : null;

  late final name = TextEditingController(text: service?.name ?? '');
  late final duration = TextEditingController(text: '${service?.durationMinutes ?? 30}');
  late final price = TextEditingController(text: service == null ? '0' : priceText(service!.priceMinor));
  late final bufferBefore = TextEditingController(text: '${service?.bufferBefore ?? 0}');
  late final bufferAfter = TextEditingController(text: '${service?.bufferAfter ?? 0}');
  late final lead = TextEditingController(text: '${service?.leadTimeMinutes ?? 60}');
  late final cancelWindow = TextEditingController(text: '${service?.cancellationWindowHours ?? 24}');

  final _repo = Get.find<ClinicRepository>();

  bool get editing => service != null;

  /// A price for the edit box: whole amounts without decimals (500), otherwise two (500.50).
  static String priceText(int minor) => minor % 100 == 0 ? '${minor ~/ 100}' : (minor / 100).toStringAsFixed(2);

  @override
  void onInit() {
    super.onInit();
    clearOnEdit({'name': name, 'duration': duration, 'price': price, 'before': bufferBefore, 'after': bufferAfter, 'lead': lead, 'cancel': cancelWindow});
  }

  @override
  void onClose() {
    for (final c in [name, duration, price, bufferBefore, bufferAfter, lead, cancelWindow]) {
      c.dispose();
    }
    super.onClose();
  }

  int? _whole(TextEditingController c) => int.tryParse(c.text.trim());

  Future<void> save() async {
    fieldErrors.clear();
    void need(String field, TextEditingController c, String label, {int min = 0}) {
      final v = _whole(c);
      if (v == null) {
        fieldErrors[field] = '$label must be a whole number.';
      } else if (v < min) {
        fieldErrors[field] = "$label can't be below $min.";
      }
    }

    if (name.text.trim().isEmpty) fieldErrors['name'] = 'Enter a service name.';
    need('duration', duration, 'Duration', min: 5);
    need('before', bufferBefore, 'Buffer before');
    need('after', bufferAfter, 'Buffer after');
    need('lead', lead, 'Minimum notice');
    need('cancel', cancelWindow, 'Cancellation window');
    final amount = double.tryParse(price.text.trim());
    if (amount == null) {
      fieldErrors['price'] = 'Price must be a number.';
    } else if (amount < 0) {
      fieldErrors['price'] = "Price can't be negative.";
    }
    if (fieldErrors.isNotEmpty) return;

    final body = {
      'name': name.text.trim(),
      'duration_minutes': _whole(duration),
      'price_minor': (amount! * 100).round(),
      'buffer_before_minutes': _whole(bufferBefore),
      'buffer_after_minutes': _whole(bufferAfter),
      'lead_time_minutes': _whole(lead),
      'cancellation_window_hours': _whole(cancelWindow),
    };
    final ok = await run(() => editing ? _repo.updateService(service!.id, body) : _repo.createService(body));
    if (ok) {
      if (Get.isRegistered<ServicesController>()) await Get.find<ServicesController>().load();
      Get.back<void>();
    }
  }
}
