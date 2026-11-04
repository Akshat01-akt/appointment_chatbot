import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../../../core/theme.dart';
import '../../../core/time.dart';
import '../../../data/models/patient_model.dart';
import '../../../widgets/cards.dart';
import '../controllers/appointments_controller.dart';

class AppointmentsView extends GetView<AppointmentsController> {
  const AppointmentsView({super.key});

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return SafeArea(
      bottom: false,
      child: Obx(() {
        if (!controller.session.signedIn) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Reveal(
                child: GlassCard(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.event_available_rounded, size: 40, color: t.booked),
                      const SizedBox(height: 12),
                      Text('See and change your visits', style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
                      const SizedBox(height: 6),
                      Text("Sign in with your email and we'll show your appointments.", textAlign: TextAlign.center, style: TextStyle(color: t.slate)),
                      const SizedBox(height: 16),
                      FilledButton(onPressed: controller.signIn, child: const Text('Sign in with email')),
                    ],
                  ),
                ),
              ),
            ),
          );
        }
        final upcoming = controller.upcoming;
        final past = controller.past;
        return RefreshIndicator(
          onRefresh: controller.load,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.all(16),
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('My appointments', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                  TextButton(onPressed: controller.signOut, child: const Text('Sign out')),
                ],
              ),
              if (controller.error.value != null)
                Padding(padding: const EdgeInsets.symmetric(vertical: 8), child: Text(controller.error.value!, style: TextStyle(color: t.danger))),
              if (controller.loading.value && controller.visits.isEmpty) const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator())),
              if (!controller.loading.value && upcoming.isEmpty)
                Padding(padding: const EdgeInsets.symmetric(vertical: 24), child: Text('No upcoming visits. Book one from the first tab.', textAlign: TextAlign.center, style: TextStyle(color: t.slate))),
              for (final (i, v) in upcoming.indexed) Reveal(index: i, child: _VisitCard(visit: v, controller: controller, upcoming: true)),
              if (past.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text('Earlier', style: TextStyle(fontWeight: FontWeight.w700, color: t.slate)),
                const SizedBox(height: 8),
                for (final v in past) _VisitCard(visit: v, controller: controller, upcoming: false),
              ],
            ],
          ),
        );
      }),
    );
  }
}

class _VisitCard extends StatelessWidget {
  const _VisitCard({required this.visit, required this.controller, required this.upcoming});

  final PatientAppointment visit;
  final AppointmentsController controller;
  final bool upcoming;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final cancelled = visit.status == 'cancelled';
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TiltCard(
        maxDegrees: 3,
        child: GlassCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(child: Text(visit.serviceName, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16))),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(color: cancelled ? t.danger.withValues(alpha: 0.12) : t.bookedSoft, borderRadius: BorderRadius.circular(20)),
                    child: Text(
                      switch (visit.status) { 'confirmed' => upcoming ? 'Confirmed' : 'Done', 'cancelled' => 'Cancelled', 'no_show' => 'Missed', _ => 'Done' },
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: cancelled ? t.danger : t.booked),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Text(visit.doctorName, style: TextStyle(color: t.slate)),
              const SizedBox(height: 4),
              Text(formatDateTime(visit.startAt, controller.zone), style: const TextStyle(fontWeight: FontWeight.w600)),
              if (upcoming && visit.canChange) ...[
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(child: OutlinedButton(onPressed: () => controller.reschedule(visit), child: const Text('Reschedule'))),
                    const SizedBox(width: 10),
                    Expanded(child: OutlinedButton(onPressed: () => controller.cancel(visit), style: OutlinedButton.styleFrom(foregroundColor: t.danger), child: const Text('Cancel'))),
                  ],
                ),
              ] else if (upcoming)
                Padding(padding: const EdgeInsets.only(top: 8), child: Text('Too close to change online. Call the clinic.', style: TextStyle(color: t.slate, fontSize: 13))),
            ],
          ),
        ),
      ),
    );
  }
}
