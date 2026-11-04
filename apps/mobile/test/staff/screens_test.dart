import 'package:ai_receptionist/app/core/theme.dart';
import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/modules/auth/bindings/auth_bindings.dart';
import 'package:ai_receptionist/staff/modules/auth/views/login_view.dart';
import 'package:ai_receptionist/staff/modules/auth/views/register_view.dart';
import 'package:ai_receptionist/staff/routes/staff_pages.dart';
import 'package:ai_receptionist/staff/routes/staff_routes.dart';
import 'package:ai_receptionist/staff/services/auth_service.dart';
import 'package:dio/dio.dart' show RequestOptions;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

/// The fake network answers on real time, so give it a moment, then let the screen settle.
/// Flutter's test font draws every letter as a wide square, which overflows rows that real text fits in.
/// Scaling it down gives realistic widths, so a layout that is too tight on a real phone still shows up.
Widget _scaled(BuildContext context, Widget? child) => MediaQuery(data: MediaQuery.of(context).copyWith(textScaler: const TextScaler.linear(0.55)), child: child!);

/// A small phone: 360 x 780 logical pixels.
void phone(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}

/// Starts the services inside `runAsync`: the first "who am I" call is real network time, not fake time.
Future<AuthService> boot(WidgetTester tester, FakeClinic clinic) async => (await tester.runAsync(() => startStaff(clinic)))!;

Future<void> settle(WidgetTester tester) async {
  await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 120)));
  await tester.pumpAndSettle();
}

/// Leaves nothing running (polling timers belong to controllers; deleting them stops the timers).
Future<void> leave(WidgetTester tester) async {
  Get.deleteAll(force: true); // disposes the controllers, which cancels their polling timers
  await tester.pumpWidget(const SizedBox());
  await tester.pump(const Duration(seconds: 1));
}

Widget app(AuthService auth) => GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, 
      initialRoute: auth.signedIn ? (auth.hasNoClinic ? StaffRoutes.invitation : (auth.needsClinicChoice ? StaffRoutes.chooseClinic : StaffRoutes.home)) : StaffRoutes.login,
      getPages: StaffPages.pages,
    );

void main() {
  setUpAll(initTimeZones);

  group('log in screen', () {
    Future<FakeClinic> open(WidgetTester tester, {Reply Function(RequestOptions)? login}) async {
      final clinic = FakeClinic(signedIn: false);
      if (login != null) clinic.on('POST /auth/login', login);
      await boot(tester, clinic);
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, 
        initialRoute: StaffRoutes.login,
        getPages: [GetPage(name: StaffRoutes.login, page: LoginView.new, binding: LoginBinding())],
      ));
      await tester.pumpAndSettle();
      return clinic;
    }

    testWidgets('submitting empty shows what is missing and sends nothing', (tester) async {
      phone(tester);
      final clinic = await open(tester);
      await tester.tap(find.widgetWithText(FilledButton, 'Log in'));
      await tester.pumpAndSettle();
      expect(find.text('Enter a valid email address.'), findsOneWidget);
      expect(find.text('Enter your password.'), findsOneWidget);
      expect(clinic.sent('POST /auth/login'), isEmpty);
      await leave(tester);
    });

    testWidgets('the password can be shown and hidden', (tester) async {
      phone(tester);
      await open(tester);
      EditableText field() => tester.widget<EditableText>(find.descendant(of: find.byKey(const Key('password')), matching: find.byType(EditableText)));
      expect(field().obscureText, isTrue);
      await tester.tap(find.byTooltip('Show password'));
      await tester.pump();
      expect(field().obscureText, isFalse);
      await leave(tester);
    });

    testWidgets('a wrong password shows the message and keeps the form', (tester) async {
      phone(tester);
      await open(tester, login: (_) => apiFail(401, 'invalid_credentials', 'Wrong email or password.'));
      await tester.enterText(find.byKey(const Key('email')), 'asha@clinic.test');
      await tester.enterText(find.byKey(const Key('password')), 'not-the-password');
      await tester.tap(find.widgetWithText(FilledButton, 'Log in'));
      await settle(tester);
      expect(find.text('Wrong email or password.'), findsOneWidget);
      expect(find.text('Log in'), findsWidgets);
      await leave(tester);
    });

    testWidgets('offers account creation and password reset', (tester) async {
      phone(tester);
      await open(tester);
      expect(find.text('Create an account'), findsOneWidget);
      expect(find.text('Forgot your password?'), findsOneWidget);
      await leave(tester);
    });
  });

  group('register screen', () {
    testWidgets('the clinic name field disappears for someone who was invited', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic(signedIn: false));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, 
        initialRoute: StaffRoutes.register,
        getPages: [GetPage(name: StaffRoutes.register, page: RegisterView.new, binding: RegisterBinding())],
      ));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('clinic')), findsOneWidget);
      await tester.tap(find.byKey(const Key('invited')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('clinic')), findsNothing);
      await leave(tester);
    });

    testWidgets('submitting empty lists the problems', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic(signedIn: false));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, 
        initialRoute: StaffRoutes.register,
        getPages: [GetPage(name: StaffRoutes.register, page: RegisterView.new, binding: RegisterBinding())],
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, 'Create account'));
      await tester.pumpAndSettle();
      expect(find.text('Enter your clinic or business name.'), findsOneWidget);
      expect(find.text('Use at least 12 characters.'), findsOneWidget);
      await leave(tester);
    });
  });

  group('who gets into which screen', () {
    testWidgets('signed out, an app screen sends you to log in', (tester) async {
      phone(tester);
      final auth = await boot(tester, FakeClinic(signedIn: false));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.services, getPages: StaffPages.pages));
      await tester.pumpAndSettle();
      expect(find.text('Log in'), findsWidgets);
      expect(find.text('Services'), findsNothing);
      expect(auth.signedIn, isFalse);
      await leave(tester);
    });

    testWidgets('signed in with no clinic, an app screen sends you to join one', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic(memberships: const []));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.services, getPages: StaffPages.pages));
      await tester.pumpAndSettle();
      expect(find.text('Join your clinic'), findsOneWidget);
      await leave(tester);
    });

    testWidgets('signed in with several clinics and none chosen, you choose first', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic(memberships: [membershipJson(Role.owner, id: 'o1', name: 'Glow'), membershipJson(Role.doctor, id: 'o2', name: 'Dental')]));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.home, getPages: StaffPages.pages));
      await tester.pumpAndSettle();
      expect(find.text('Choose a clinic'), findsOneWidget);
      expect(find.text('Glow'), findsOneWidget);
      expect(find.text('Dental'), findsOneWidget);
      await leave(tester);
    });

    testWidgets('signed in, the log in screen sends you on into the app', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic());
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.login, getPages: StaffPages.pages));
      await settle(tester);
      expect(find.text('Overview'), findsWidgets);
      expect(find.widgetWithText(FilledButton, 'Log in'), findsNothing);
      await leave(tester);
    });

    testWidgets('a person in a clinic can open an app screen directly', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic());
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.services, getPages: StaffPages.pages));
      await settle(tester);
      expect(find.text('Services'), findsOneWidget);
      expect(find.text('Consultation'), findsOneWidget);
      await leave(tester);
    });
  });

  group('the app for each role', () {
    Future<void> open(WidgetTester tester, Role role, {bool verified = true}) async {
      final auth = await boot(tester, FakeClinic(role: role, verified: verified));
      await tester.pumpWidget(app(auth));
      await settle(tester);
    }

    testWidgets('a receptionist has Overview, Calendar, Inbox and More, and may book appointments', (tester) async {
      phone(tester);
      await open(tester, Role.receptionist);
      for (final label in ['Overview', 'Calendar', 'Inbox', 'More']) {
        expect(find.descendant(of: find.byType(NavigationBar), matching: find.text(label)), findsOneWidget, reason: label);
      }
      await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('Calendar')));
      await settle(tester);
      expect(find.byKey(const Key('new-appointment')), findsOneWidget);
      await leave(tester);
    });

    testWidgets('a doctor has no Inbox tab', (tester) async {
      phone(tester);
      await open(tester, Role.doctor);
      expect(find.descendant(of: find.byType(NavigationBar), matching: find.text('Inbox')), findsNothing);
      expect(find.descendant(of: find.byType(NavigationBar), matching: find.text('Calendar')), findsOneWidget);
      await leave(tester);
    });

    testWidgets('More lists only what the role may open', (tester) async {
      phone(tester);
      await open(tester, Role.receptionist);
      await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('More')));
      await settle(tester);
      expect(find.byKey(const Key('more-Services')), findsOneWidget);
      expect(find.byKey(const Key('more-Calls')), findsOneWidget);
      expect(find.byKey(const Key('more-Knowledge')), findsNothing);
      expect(find.byKey(const Key('more-Receptionist')), findsNothing);
      await leave(tester);
    });

    testWidgets('an owner sees everything in More', (tester) async {
      phone(tester);
      await open(tester, Role.owner);
      await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('More')));
      await settle(tester);
      for (final label in ['Calls', 'Services', 'Staff', 'Receptionist', 'Knowledge', 'Settings']) {
        expect(find.byKey(Key('more-$label')), findsOneWidget, reason: label);
      }
      await leave(tester);
    });

    testWidgets('the header shows the clinic and the role', (tester) async {
      phone(tester);
      await open(tester, Role.clinicAdmin);
      expect(find.text('Glow Clinic'), findsOneWidget);
      expect(find.text('Clinic admin'), findsOneWidget);
      await leave(tester);
    });

    testWidgets('an unverified email shows a banner that goes away when verified', (tester) async {
      phone(tester);
      await open(tester, Role.owner, verified: false);
      expect(find.text('Verify your email to keep your account secure.'), findsOneWidget);
      await leave(tester);
      await open(tester, Role.owner);
      expect(find.text('Verify your email to keep your account secure.'), findsNothing);
      await leave(tester);
    });

    testWidgets('a receptionist opening Services sees it read-only', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic(role: Role.receptionist));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.services, getPages: StaffPages.pages));
      await settle(tester);
      expect(find.text('Consultation'), findsOneWidget);
      expect(find.byKey(const Key('add-service')), findsNothing);
      expect(find.text('Delete'), findsNothing);
      expect(find.text('Only owners and admins can change services.'), findsOneWidget);
      await leave(tester);
    });

    testWidgets('an owner opening Services can add, edit and delete', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic());
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.services, getPages: StaffPages.pages));
      await settle(tester);
      expect(find.byKey(const Key('add-service')), findsOneWidget);
      expect(find.text('Edit'), findsOneWidget);
      expect(find.text('Delete'), findsOneWidget);
      await leave(tester);
    });

    testWidgets('a branch admin opening Staff can add people; a doctor cannot', (tester) async {
      phone(tester);
      await boot(tester, FakeClinic(role: Role.branchAdmin));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.staff, getPages: StaffPages.pages));
      await settle(tester);
      expect(find.byKey(const Key('add-staff')), findsOneWidget);
      await leave(tester);
      await boot(tester, FakeClinic(role: Role.doctor));
      await tester.pumpWidget(GetMaterialApp(theme: buildTheme(Tokens.light, Brightness.light), builder: _scaled, initialRoute: StaffRoutes.staff, getPages: StaffPages.pages));
      await settle(tester);
      expect(find.byKey(const Key('add-staff')), findsNothing);
      await leave(tester);
    });
  });
}
