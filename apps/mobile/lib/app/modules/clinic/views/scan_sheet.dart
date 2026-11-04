import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../../core/theme.dart';
import '../controllers/clinic_controller.dart';

/// Camera view that returns the first clinic QR code it sees.
class ScanSheet extends StatefulWidget {
  const ScanSheet({super.key});

  @override
  State<ScanSheet> createState() => _ScanSheetState();
}

class _ScanSheetState extends State<ScanSheet> {
  bool _done = false;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Container(
      height: MediaQuery.sizeOf(context).height * 0.6,
      margin: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: t.surface, borderRadius: BorderRadius.circular(28)),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          MobileScanner(
            onDetect: (capture) {
              if (_done) return;
              final value = ClinicController.firstClinicValue(capture);
              if (value != null) {
                _done = true;
                Get.back<String>(result: value);
              }
            },
            errorBuilder: (context, error) => Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text(
                  "The camera isn't available. Allow camera access in your phone's settings, or type the clinic code instead.",
                  textAlign: TextAlign.center,
                  style: TextStyle(color: t.ink),
                ),
              ),
            ),
          ),
          Positioned(top: 8, right: 8, child: IconButton.filledTonal(onPressed: () => Get.back<void>(), icon: const Icon(Icons.close_rounded), tooltip: 'Close')),
        ],
      ),
    );
  }
}
