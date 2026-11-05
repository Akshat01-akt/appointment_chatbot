import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../../entry/entry.dart';
import '../../../core/theme.dart';
import '../../../widgets/cards.dart';
import '../controllers/clinic_controller.dart';

class ClinicView extends GetView<ClinicController> {
  const ClinicView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Reveal(
                    child: Container(
                      width: 56,
                      height: 56,
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(18),
                        gradient: LinearGradient(colors: [t.booked, Tokens.violet]),
                        boxShadow: [BoxShadow(color: t.booked.withValues(alpha: 0.4), blurRadius: 24, offset: const Offset(0, 10), spreadRadius: -6)],
                      ),
                      child: const Icon(Icons.favorite_rounded, color: Colors.white, size: 28),
                    ),
                  ),
                  const SizedBox(height: 24),
                  Reveal(index: 1, child: Text('Find your clinic', style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800))),
                  const SizedBox(height: 8),
                  Reveal(
                    index: 2,
                    child: Text('Scan the QR code at the clinic, or type the clinic code or booking link they gave you.', style: TextStyle(color: t.slate, fontSize: 15)),
                  ),
                  const SizedBox(height: 24),
                  Reveal(
                    index: 3,
                    child: TiltCard(
                      maxDegrees: 3,
                      child: GlassCard(
                        child: Obx(
                          () => Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              TextField(
                                key: const Key('clinic-field'),
                                controller: controller.text,
                                enabled: !controller.busy.value,
                                autocorrect: false,
                                keyboardType: TextInputType.url,
                                textInputAction: TextInputAction.go,
                                onSubmitted: controller.submit,
                                decoration: const InputDecoration(labelText: 'Clinic code or link', hintText: 'glow-clinic'),
                              ),
                              AnimatedSize(
                                duration: const Duration(milliseconds: 250),
                                child: controller.error.value == null
                                    ? const SizedBox(width: double.infinity)
                                    : Padding(
                                        padding: const EdgeInsets.only(top: 10),
                                        child: Text(controller.error.value!, style: TextStyle(color: t.danger), key: const Key('clinic-error')),
                                      ),
                              ),
                              Theme(
                                data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
                                child: ExpansionTile(
                                  key: const Key('server-tile'),
                                  initiallyExpanded: !controller.server.configured.value,
                                  tilePadding: EdgeInsets.zero,
                                  childrenPadding: const EdgeInsets.only(bottom: 8),
                                  title: Text('Server address', style: TextStyle(color: t.slate, fontSize: 14)),
                                  subtitle: Text(controller.server.origin.value, style: TextStyle(color: t.slate, fontSize: 12)),
                                  children: [
                                    TextField(
                                      key: const Key('server-field'),
                                      controller: controller.serverField,
                                      enabled: !controller.busy.value,
                                      autocorrect: false,
                                      keyboardType: TextInputType.url,
                                      decoration: const InputDecoration(labelText: 'Server address', hintText: 'http://192.168.1.20:3000', helperText: "Scanning your clinic's QR code sets this for you.", helperMaxLines: 2),
                                    ),
                                  ],
                                ),
                              ),
                              const SizedBox(height: 6),
                              Pressable(
                                child: FilledButton(
                                  onPressed: controller.busy.value ? null : () => controller.submit(controller.text.text),
                                  child: controller.busy.value
                                      ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5))
                                      : const Text('Continue'),
                                ),
                              ),
                              const SizedBox(height: 10),
                              Pressable(
                                child: OutlinedButton.icon(
                                  onPressed: controller.busy.value ? null : controller.scan,
                                  icon: const Icon(Icons.qr_code_scanner_rounded),
                                  label: const Text('Scan QR code'),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Center(child: TextButton(key: const Key('switch-side'), onPressed: () => Get.find<ModeService>().switchSide(), child: const Text('I work at a clinic'))),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
