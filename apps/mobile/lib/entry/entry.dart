import 'dart:async';

import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../app/core/theme.dart';
import '../app/services/storage_service.dart';
import '../app/widgets/cards.dart';
import '../staff/routes/staff_routes.dart';
import '../staff/services/auth_service.dart';
import '../app/routes/app_routes.dart';

abstract class EntryRoutes {
  static const welcome = '/welcome';
}

/// Which side of the app this phone uses: a patient booking visits, or clinic staff. Remembered so the choice is
/// asked once; "Switch" on the clinic and login screens clears it.
enum AppMode { patient, staff }

class ModeService extends GetxService {
  ModeService(this._store);

  final StorageService _store;
  static const _key = 'app_mode';

  AppMode? get mode => switch (_store.read(_key)) {
        'patient' => AppMode.patient,
        'staff' => AppMode.staff,
        _ => null,
      };

  Future<void> choose(AppMode mode) => _store.write(_key, mode.name);

  /// Forget the choice and show the welcome screen again.
  Future<void> switchSide() async {
    await _store.remove(_key);
    Get.offAllNamed<void>(EntryRoutes.welcome);
  }
}

/// The first screen on a fresh install: two ways in.
class WelcomeView extends StatelessWidget {
  const WelcomeView({super.key});

  Future<void> _pick(AppMode mode) async {
    await Get.find<ModeService>().choose(mode);
    if (mode == AppMode.staff) unawaited(Get.find<AuthService>().refresh()); // the staff start screen waits for this
    Get.offAllNamed<void>(mode == AppMode.patient ? AppRoutes.clinic : StaffRoutes.start);
  }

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
                crossAxisAlignment: CrossAxisAlignment.stretch,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Reveal(child: Text('Welcome', style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800))),
                  const SizedBox(height: 8),
                  Reveal(index: 1, child: Text('How are you using the app?', style: TextStyle(color: t.slate, fontSize: 15))),
                  const SizedBox(height: 24),
                  Reveal(
                    index: 2,
                    child: _Choice(
                      key: const Key('choose-patient'),
                      icon: Icons.event_available_rounded,
                      title: "I'm a patient",
                      subtitle: "Enter your clinic's code or scan its QR code to book and manage visits.",
                      onTap: () => _pick(AppMode.patient),
                    ),
                  ),
                  const SizedBox(height: 14),
                  Reveal(
                    index: 3,
                    child: _Choice(
                      key: const Key('choose-staff'),
                      icon: Icons.local_hospital_rounded,
                      title: 'I work at a clinic',
                      subtitle: 'Log in to manage your calendar, conversations and settings.',
                      onTap: () => _pick(AppMode.staff),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Choice extends StatelessWidget {
  const _Choice({super.key, required this.icon, required this.title, required this.subtitle, required this.onTap});

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Pressable(
      child: GlassCard(
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(16),
          child: Row(
            children: [
              Icon(icon, color: t.booked, size: 32),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
                    const SizedBox(height: 4),
                    Text(subtitle, style: TextStyle(color: t.slate, fontSize: 14)),
                  ],
                ),
              ),
              Icon(Icons.chevron_right_rounded, color: t.slate),
            ],
          ),
        ),
      ),
    );
  }
}
