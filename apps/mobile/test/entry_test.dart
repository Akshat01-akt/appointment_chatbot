import 'package:ai_receptionist/app.dart';
import 'package:ai_receptionist/app/routes/app_routes.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:ai_receptionist/entry/entry.dart';
import 'package:ai_receptionist/staff/routes/staff_routes.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

void main() {
  Future<ModeService> start({Map<String, Object> saved = const {}}) async {
    await startServices((_) => ok(catalogJson()), saved: saved);
    final m = Get.put<ModeService>(ModeService(Get.find<StorageService>()), permanent: true);
    return m;
  }

  test('a fresh install shows the welcome screen', () async {
    await start();
    expect(ReceptionistApp.initialRoute(), EntryRoutes.welcome);
  });

  test('a remembered patient with no clinic opens the clinic code screen', () async {
    await start(saved: {'app_mode': 'patient'});
    expect(ReceptionistApp.initialRoute(), AppRoutes.clinic);
  });

  test('a remembered staff member opens the staff start screen', () async {
    await start(saved: {'app_mode': 'staff'});
    expect(ReceptionistApp.initialRoute(), StaffRoutes.start);
  });

  test('the patient and staff routes do not share a path', () {
    expect(AppRoutes.shell, isNot(StaffRoutes.home));
  });

  testWidgets('the welcome screen offers both sides and remembers the patient choice', (tester) async {
    final mode = await start();
    await tester.pumpWidget(testApp(initialRoute: EntryRoutes.welcome, pages: [
      GetPage(name: EntryRoutes.welcome, page: WelcomeView.new),
      GetPage(name: AppRoutes.clinic, page: () => const Scaffold(body: Text('Clinic code screen'))),
    ]));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('choose-staff')), findsOneWidget);
    await tester.tap(find.byKey(const Key('choose-patient')));
    await tester.pumpAndSettle();
    expect(find.text('Clinic code screen'), findsOneWidget);
    expect(mode.mode, AppMode.patient);
  });
}
