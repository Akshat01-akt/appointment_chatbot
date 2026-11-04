import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/app/data/models/patient_model.dart';
import 'package:ai_receptionist/app/modules/booking/bindings/booking_binding.dart';
import 'package:ai_receptionist/app/modules/booking/controllers/booking_controller.dart';
import 'package:ai_receptionist/app/modules/booking/views/booking_view.dart';
import 'package:ai_receptionist/app/modules/clinic/bindings/clinic_binding.dart';
import 'package:ai_receptionist/app/modules/clinic/views/clinic_view.dart';
import 'package:ai_receptionist/app/routes/app_routes.dart';
import 'package:ai_receptionist/app/services/clinic_service.dart';
import 'package:ai_receptionist/app/services/session_service.dart';
import 'package:ai_receptionist/app/widgets/cards.dart';
import 'package:ai_receptionist/app/widgets/slot_pickers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../support.dart';

/// The fake network answers on real time, so let it finish before checking what the screen shows.
Future<void> loaded(WidgetTester tester) async {
  await tester.runAsync(() => until(() => Get.find<BookingController>().slots.value.data != null));
  await tester.pumpAndSettle();
}

void main() {
  setUpAll(initTimeZones);

  group('clinic code screen', () {
    Future<void> open(WidgetTester tester, Reply Function(String path) reply) async {
      await startServices((r) => reply(r.path));
      await tester.pumpWidget(testApp(initialRoute: AppRoutes.clinic, pages: [
        GetPage(name: AppRoutes.clinic, page: ClinicView.new, binding: ClinicBinding()),
        GetPage(name: AppRoutes.shell, page: () => const Scaffold(body: Text('Shell reached'))),
      ]));
      await tester.pumpAndSettle();
    }

    testWidgets('shows how to find the clinic', (tester) async {
      await open(tester, (_) => ok(catalogJson()));
      expect(find.text('Find your clinic'), findsOneWidget);
      expect(find.text('Scan QR code'), findsOneWidget);
    });

    testWidgets('an empty code shows a hint and stays on the screen', (tester) async {
      await open(tester, (_) => ok(catalogJson()));
      await tester.tap(find.text('Continue'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('clinic-error')), findsOneWidget);
      expect(find.text('Shell reached'), findsNothing);
    });

    testWidgets('an unknown clinic shows "couldn\'t find" and stays', (tester) async {
      await open(tester, (_) => apiFail(404, 'not_found', 'x'));
      await tester.enterText(find.byKey(const Key('clinic-field')), 'ghost');
      await tester.tap(find.text('Continue'));
      await tester.pumpAndSettle();
      expect(find.textContaining("couldn't find that clinic"), findsOneWidget);
      expect(find.text('Shell reached'), findsNothing);
    });

    testWidgets('a good code (or a pasted booking link) opens the app', (tester) async {
      await open(tester, (_) => ok(catalogJson()));
      await tester.enterText(find.byKey(const Key('clinic-field')), 'https://example.com/book/glow');
      await tester.tap(find.text('Continue'));
      await tester.pumpAndSettle();
      expect(find.text('Shell reached'), findsOneWidget);
      expect(Get.find<ClinicService>().slug.value, 'glow');
    });
  });

  group('booking form', () {
    Future<void> open(WidgetTester tester) async {
      await startServices((r) {
        if (r.path.endsWith('/availability')) {
          return ok([
            {'staff_id': 'd1', 'start_at': DateTime.utc(2026, 11, 5, 10, 30).toIso8601String()},
            {'staff_id': 'd1', 'start_at': DateTime.utc(2026, 11, 5, 5, 0).toIso8601String()},
          ]);
        }
        return ok(catalogJson());
      });
      chooseClinic();
      Get.find<SessionService>().me.value = null;
      await tester.pumpWidget(testApp(initialRoute: AppRoutes.book, pages: [
        GetPage(name: AppRoutes.book, page: BookingView.new, binding: BookingBinding()),
      ]));
      await tester.pumpAndSettle();
    }

    testWidgets('lists the treatments with duration and price', (tester) async {
      await open(tester);
      expect(find.text('What do you need?'), findsOneWidget);
      expect(find.text('Skin Consultation'), findsOneWidget);
      expect(find.textContaining('30 min'), findsOneWidget);
      expect(find.text('Free'), findsNothing); // "Dental Check" is free: shown as part of its line
      expect(find.textContaining('Free'), findsOneWidget);
    });

    testWidgets('Confirm is disabled until a time is chosen and the patient signs in', (tester) async {
      await open(tester);
      final confirm = find.byKey(const Key('confirm'));
      expect(tester.widget<FilledButton>(confirm).onPressed, isNull);
      expect(find.textContaining('Pick a time, then sign in'), findsOneWidget);
    });

    testWidgets('walks through treatment, doctor and time to the details step', (tester) async {
      await open(tester);
      await tester.tap(find.text('Skin Consultation'));
      await tester.pumpAndSettle();
      expect(find.text('Who would you like to see?'), findsOneWidget);
      expect(find.text('Dr Meera Nair'), findsOneWidget);

      await tester.tap(find.text('Dr Meera Nair'));
      await tester.pumpAndSettle();
      await loaded(tester);
      expect(find.text('Morning'), findsOneWidget); // 5:00 UTC is 10:30 in Kolkata
      expect(find.text('10:30 am'), findsOneWidget);

      await tester.tap(find.text('10:30 am'));
      await tester.pumpAndSettle();
      expect(find.text('Your details'), findsOneWidget);
      expect(find.text('Sign in with email to confirm'), findsOneWidget);
    });

    testWidgets('a signed-in patient sees their email and name, and Confirm needs consent', (tester) async {
      await open(tester);
      Get.find<SessionService>().me.value = const PatientMe(email: 'p@x.com', name: 'Priya Shah');
      await tester.tap(find.text('Skin Consultation'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Dr Meera Nair'));
      await loaded(tester);
      await tester.tap(find.text('10:30 am'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Signed in as p@x.com'), findsOneWidget);
      expect(tester.widget<TextField>(find.byKey(const Key('name-field'))).controller?.text, 'Priya Shah');
      expect(tester.widget<FilledButton>(find.byKey(const Key('confirm'))).onPressed, isNull);

      await tester.ensureVisible(find.byKey(const Key('consent')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('consent')));
      await tester.pumpAndSettle();
      expect(tester.widget<FilledButton>(find.byKey(const Key('confirm'))).onPressed, isNotNull);
    });

    testWidgets('Confirm turns on when a person with no saved name types one and ticks consent', (tester) async {
      await open(tester);
      // Signed in, but the account has no name yet, so the button depends on what is typed and ticked.
      Get.find<SessionService>().me.value = const PatientMe(email: 'new@x.com', name: null);
      await tester.tap(find.text('Skin Consultation'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Dr Meera Nair'));
      await loaded(tester);
      await tester.tap(find.text('10:30 am'));
      await tester.pumpAndSettle();
      FilledButton confirm() => tester.widget<FilledButton>(find.byKey(const Key('confirm')));
      expect(confirm().onPressed, isNull);

      await tester.ensureVisible(find.byKey(const Key('consent')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('consent')));
      await tester.pumpAndSettle();
      expect(confirm().onPressed, isNull); // consent alone is not enough: there is still no name

      await tester.enterText(find.byKey(const Key('name-field')), 'Phone Test');
      await tester.pumpAndSettle();
      expect(confirm().onPressed, isNotNull);

      await tester.enterText(find.byKey(const Key('name-field')), '   ');
      await tester.pumpAndSettle();
      expect(confirm().onPressed, isNull); // clearing the name turns it off again
    });
  });

  group('shared widgets', () {
    testWidgets('TiltCard never takes the tap away from what is inside', (tester) async {
      var taps = 0;
      await tester.pumpWidget(testApp(home: Scaffold(body: Center(child: TiltCard(child: FilledButton(onPressed: () => taps++, child: const Text('Tap me')))))));
      await tester.tap(find.text('Tap me'));
      await tester.pumpAndSettle();
      expect(taps, 1);
    });

    testWidgets('DayStrip only lets open days be chosen', (tester) async {
      final days = nextDays('Asia/Kolkata', now: DateTime.utc(2026, 11, 4, 5), count: 3);
      String? chosen;
      await tester.pumpWidget(testApp(home: Scaffold(body: DayStrip(days: days, selected: null, isOpen: (w) => w != days[1].weekday, onSelect: (d) => chosen = d))));
      await tester.tap(find.text('${days[1].dayOfMonth}'));
      expect(chosen, isNull); // the closed day
      await tester.tap(find.text('${days[0].dayOfMonth}'));
      expect(chosen, days[0].ymd);
    });

    testWidgets('TimeGrid explains an empty day, a failure and a wait', (tester) async {
      Future<void> show(AsyncValue2<List<dynamic>> v) => tester.pumpWidget(testApp(home: Scaffold(body: TimeGrid(slots: AsyncValue2(data: const [], loading: v.loading, failed: v.failed), zone: 'Asia/Kolkata', selected: null, onSelect: (_) {}))));
      await show(const AsyncValue2());
      expect(find.text('No free times this day. Try another day.'), findsOneWidget);
      await show(const AsyncValue2(failed: true));
      expect(find.textContaining("couldn't load the times"), findsOneWidget);
      await show(const AsyncValue2(loading: true));
      expect(find.text('Finding free times…'), findsOneWidget);
    });
  });
}
