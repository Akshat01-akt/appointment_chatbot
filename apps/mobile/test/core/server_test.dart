import 'package:ai_receptionist/app/core/api.dart';
import 'package:ai_receptionist/app/core/server.dart';
import 'package:ai_receptionist/app/modules/clinic/bindings/clinic_binding.dart';
import 'package:ai_receptionist/app/modules/clinic/controllers/clinic_controller.dart';
import 'package:ai_receptionist/app/modules/clinic/views/clinic_view.dart';
import 'package:ai_receptionist/app/routes/app_routes.dart';
import 'package:ai_receptionist/app/services/clinic_service.dart';
import 'package:ai_receptionist/app/services/server_service.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/login_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../staff/support.dart' as staff;
import '../support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('server addresses', () {
    test('a booking link gives its server, without the path', () {
      expect(normalizeServer('http://192.168.1.20:3000/book/glow'), 'http://192.168.1.20:3000');
      expect(normalizeServer('https://clinic.example.com/book/glow?form=1'), 'https://clinic.example.com');
      expect(normalizeServer('  HTTPS://Clinic.Example.com/x '), 'https://Clinic.Example.com'.replaceFirst('Clinic.Example.com', 'Clinic.Example.com'));
    });

    test('a bare address gets a scheme: http for local networks, https for public names', () {
      expect(normalizeServer('192.168.1.20:3000'), 'http://192.168.1.20:3000');
      expect(normalizeServer('10.0.2.2:8000'), 'http://10.0.2.2:8000');
      expect(normalizeServer('172.20.0.5'), 'http://172.20.0.5');
      expect(normalizeServer('localhost:3000'), 'http://localhost:3000');
      expect(normalizeServer('clinic.example.com'), 'https://clinic.example.com');
      expect(normalizeServer('8.8.8.8:3000'), 'https://8.8.8.8:3000');
    });

    test('things that are not addresses are refused', () {
      for (final bad in ['', '   ', 'glow', 'two words', 'ftp://x.com', '/book/glow']) {
        expect(normalizeServer(bad), isNull, reason: bad);
      }
    });

    test('only a real link carries a server; a bare clinic code does not', () {
      expect(serverFromLink('https://clinic.example.com/book/glow'), 'https://clinic.example.com');
      expect(serverFromLink('glow'), isNull);
      expect(serverFromLink('192.168.1.20:3000'), isNull);
    });

    test('localhost and its relatives are recognised as the computer itself', () {
      for (final o in ['http://localhost:3000', 'http://127.0.0.1:8000', 'http://127.1.2.3', 'http://0.0.0.0:3000']) {
        expect(isLoopback(o), isTrue, reason: o);
      }
      for (final o in ['http://192.168.1.20:3000', 'https://clinic.example.com', 'http://10.0.2.2:8000']) {
        expect(isLoopback(o), isFalse, reason: o);
      }
    });
  });

  group('the server service', () {
    test('starts from the built-in address when nothing is saved', () async {
      await startServices((_) => ok(catalogJson()));
      expect(Get.find<ServerService>().origin.value, 'http://localhost:8000');
      expect(Get.find<ApiClient>().origin, 'http://localhost:8000');
    });

    test('setting a server points the client at it and remembers it', () async {
      await startServices((_) => ok(catalogJson()));
      await Get.find<ServerService>().set('192.168.1.20:3000');
      expect(Get.find<ApiClient>().origin, 'http://192.168.1.20:3000');
      expect(Get.find<StorageService>().read('server_origin'), 'http://192.168.1.20:3000');
    });

    test('a saved server is used on the next start', () async {
      await startServices((_) => ok(catalogJson()), saved: {'server_origin': 'https://clinic.example.com'});
      expect(Get.find<ServerService>().origin.value, 'https://clinic.example.com');
      expect(Get.find<ApiClient>().origin, 'https://clinic.example.com');
    });

    test('a non-address is refused and nothing changes', () async {
      await startServices((_) => ok(catalogJson()));
      await expectLater(Get.find<ServerService>().set('not an address'), throwsArgumentError);
      expect(Get.find<ServerService>().origin.value, 'http://localhost:8000');
    });
  });

  group('patient app: the clinic link decides the server', () {
    /// Opens the clinic screen in a small app, so choosing a clinic can move on to the next screen.
    Future<ClinicController> open(WidgetTester tester, {Map<String, Object> saved = const {}}) async {
      await tester.runAsync(() => startServices((r) => ok(catalogJson()), saved: saved));
      await tester.pumpWidget(testApp(initialRoute: AppRoutes.clinic, pages: [
        GetPage(name: AppRoutes.clinic, page: ClinicView.new, binding: ClinicBinding()),
        GetPage(name: AppRoutes.shell, page: () => const Scaffold(body: Text('Shell reached'))),
      ]));
      await tester.pumpAndSettle();
      return Get.find<ClinicController>();
    }

    Future<void> submit(WidgetTester tester, ClinicController c, String input) async {
      await tester.runAsync(() => c.submit(input));
      await tester.pumpAndSettle();
    }

    testWidgets('a scanned link with a network address sets the server and finds the clinic', (tester) async {
      final c = await open(tester);
      await submit(tester, c, 'http://192.168.1.20:3000/book/glow');
      expect(Get.find<ApiClient>().origin, 'http://192.168.1.20:3000');
      expect(Get.find<ServerService>().origin.value, 'http://192.168.1.20:3000');
      expect(Get.find<ClinicService>().slug.value, 'glow');
      expect(find.text('Shell reached'), findsOneWidget);
    });

    testWidgets('a deployed link works the same way, with no setup', (tester) async {
      final c = await open(tester);
      await submit(tester, c, 'https://clinic.example.com/book/glow');
      expect(Get.find<ApiClient>().origin, 'https://clinic.example.com');
      expect(Get.find<ClinicService>().slug.value, 'glow');
    });

    testWidgets('a bare code keeps whatever server the app already uses', (tester) async {
      final c = await open(tester, saved: {'server_origin': 'http://192.168.1.20:3000'});
      await submit(tester, c, 'glow');
      expect(Get.find<ApiClient>().origin, 'http://192.168.1.20:3000');
      expect(Get.find<ClinicService>().slug.value, 'glow');
    });

    testWidgets('a server typed under Server address is used for a bare code', (tester) async {
      final c = await open(tester);
      c.serverField.text = '192.168.1.30:3000';
      await submit(tester, c, 'glow');
      expect(Get.find<ApiClient>().origin, 'http://192.168.1.30:3000');
      expect(Get.find<ClinicService>().slug.value, 'glow');
    });

    test('a localhost link is refused with the reason, and the server is left alone', () async {
      await startServices((_) => ok(catalogJson()));
      final c = Get.put(ClinicController());
      await c.submit('http://localhost:3000/book/glow');
      expect(c.error.value, contains('only works on the computer it came from'));
      expect(Get.find<ClinicService>().hasClinic, isFalse);
      expect(Get.find<ApiClient>().origin, 'http://localhost:8000');
    });

    test('a typed server that is not an address is refused', () async {
      await startServices((_) => ok(catalogJson()));
      final c = Get.put(ClinicController());
      c.serverField.text = 'what is this';
      await c.submit('glow');
      expect(c.error.value, contains('Enter the server address'));
      expect(Get.find<ClinicService>().hasClinic, isFalse);
    });

    test('a new server that cannot be reached is dropped, and the old one kept', () async {
      final adapter = await startServices((_) => ok(catalogJson()), saved: {'server_origin': 'http://192.168.1.20:3000'});
      adapter.offline = true;
      final c = Get.put(ClinicController());
      await c.submit('http://192.168.1.99:3000/book/glow');
      expect(c.error.value, contains('Could not reach http://192.168.1.99:3000')); // names the address that failed
      expect(Get.find<ServerService>().origin.value, 'http://192.168.1.20:3000');
      expect(Get.find<ApiClient>().origin, 'http://192.168.1.20:3000');
      expect(c.serverField.text, 'http://192.168.1.20:3000');
      expect(Get.find<ClinicService>().hasClinic, isFalse);
    });
  });

  group('staff app: the login screen can set the server', () {
    test('the address typed on the login screen is used for signing in', () async {
      final clinic = staff.FakeClinic(signedIn: false)..on('POST /auth/login', (_) => apiFail(401, 'invalid_credentials', 'Wrong email or password.'));
      await staff.startStaff(clinic);
      final c = Get.put(LoginController());
      c.serverField.text = '192.168.1.20:3000';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'x';
      await c.submit();
      expect(Get.find<ApiClient>().origin, 'http://192.168.1.20:3000');
      expect(c.error.value, 'Wrong email or password.'); // the request did go out, to the new address
    });

    test('a server that is not an address is flagged on the field and nothing is sent', () async {
      final clinic = staff.FakeClinic(signedIn: false);
      await staff.startStaff(clinic);
      final c = Get.put(LoginController());
      c.serverField.text = 'nonsense words';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'x';
      await c.submit();
      expect(c.fieldError('server'), contains('Enter the server address'));
      expect(clinic.sent('POST /auth/login'), isEmpty);
    });

    test('a new address that cannot be reached is dropped, so the app is not left pointing nowhere', () async {
      final clinic = staff.FakeClinic(signedIn: false);
      await staff.startStaff(clinic, saved: {'server_origin': 'http://192.168.1.20:3000'});
      clinic.adapter.offline = true;
      final c = Get.put(LoginController());
      c.serverField.text = 'http://192.168.1.99:3000';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'x';
      await c.submit();
      expect(c.error.value, contains('Could not reach http://192.168.1.99:3000'));
      expect(Get.find<ServerService>().origin.value, 'http://192.168.1.20:3000');
      expect(c.serverField.text, 'http://192.168.1.20:3000');
    });
  });
}
