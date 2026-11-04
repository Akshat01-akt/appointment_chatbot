import 'package:ai_receptionist/app/modules/auth/controllers/sign_in_controller.dart';
import 'package:ai_receptionist/app/modules/clinic/controllers/clinic_controller.dart';
import 'package:ai_receptionist/app/services/clinic_service.dart';
import 'package:ai_receptionist/app/services/session_service.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('clinic code', () {
    test('rejects input that is not a clinic code or link', () async {
      final adapter = await startServices((_) => ok(catalogJson()));
      final c = Get.put(ClinicController());
      await c.submit('two words');
      expect(c.error.value, contains('Enter the clinic code'));
      expect(adapter.requests, isEmpty); // nothing was asked of the server
    });

    test('an unknown clinic says so and is not remembered', () async {
      await startServices((_) => apiFail(404, 'not_found', 'nope'));
      final c = Get.put(ClinicController());
      await c.submit('ghost');
      expect(c.error.value, contains("couldn't find that clinic"));
      expect(Get.find<ClinicService>().hasClinic, isFalse);
      expect(Get.find<StorageService>().read('clinic_slug'), isNull);
      expect(c.busy.value, isFalse);
    });

    test('a network failure shows the network message, not "not found"', () async {
      final adapter = await startServices((_) => ok(catalogJson()));
      adapter.offline = true;
      final c = Get.put(ClinicController());
      await c.submit('glow');
      expect(c.error.value, contains('only means something on the computer itself'));
    });

    test('choosing a clinic stores the code and loads its catalog', () async {
      await startServices((_) => ok(catalogJson()));
      final clinic = Get.find<ClinicService>();
      await clinic.choose('glow');
      expect(clinic.slug.value, 'glow');
      expect(clinic.catalog.value?.clinicName, 'Glow Clinic');
      expect(clinic.timeZone, 'Asia/Kolkata');
      expect(Get.find<StorageService>().read('clinic_slug'), 'glow');
    });

    test('the saved clinic is remembered on the next start', () async {
      await startServices((_) => ok(catalogJson()), saved: {'clinic_slug': 'glow'});
      final clinic = Get.find<ClinicService>()..onInit();
      expect(clinic.hasClinic, isTrue);
      await until(() => clinic.catalog.value != null);
      expect(clinic.catalog.value?.clinicName, 'Glow Clinic');
    });

    test('forgetting the clinic clears the saved code', () async {
      await startServices((_) => ok(catalogJson()));
      final clinic = Get.find<ClinicService>();
      await clinic.choose('glow');
      await clinic.forget();
      expect(clinic.hasClinic, isFalse);
      expect(Get.find<StorageService>().read('clinic_slug'), isNull);
    });
  });

  group('sign-in', () {
    Future<SignInController> start({Reply Function(String path)? reply}) async {
      await startServices((r) {
        if (r.path.endsWith('/patient/otp')) return reply?.call(r.path) ?? (status: 204, body: null);
        if (r.path.endsWith('/patient/verify')) return reply?.call(r.path) ?? ok({'email': 'p@x.com', 'name': null});
        return ok(catalogJson());
      });
      chooseClinic();
      return Get.put(SignInController());
    }

    test('a bad email is caught before anything is sent', () async {
      final c = await start();
      c.email.text = 'not-an-email';
      await c.sendCode();
      expect(c.error.value, 'Enter a valid email address.');
      expect(c.sent.value, isFalse);
    });

    test('asking for a code moves to the code step', () async {
      final c = await start();
      c.email.text = ' p@x.com ';
      await c.sendCode();
      expect(c.sent.value, isTrue);
      expect(c.error.value, isNull);
    });

    test('a refused code request shows the server message', () async {
      final c = await start(reply: (_) => apiFail(429, 'rate_limited', 'Too many codes. Try later.'));
      c.email.text = 'p@x.com';
      await c.sendCode();
      expect(c.sent.value, isFalse);
      expect(c.error.value, 'Too many codes. Try later.');
    });

    test('a wrong code stays on the code step with the reason', () async {
      final c = await start(reply: (p) => p.endsWith('/verify') ? apiFail(400, 'invalid_code', 'That code is wrong or expired.') : (status: 204, body: null));
      c.email.text = 'p@x.com';
      await c.sendCode();
      c.code.text = '000000';
      await c.verify();
      expect(c.error.value, 'That code is wrong or expired.');
      expect(c.sent.value, isTrue);
      expect(Get.find<SessionService>().signedIn, isFalse);
    });

    test('using a different email goes back and clears the code', () async {
      final c = await start();
      c.email.text = 'p@x.com';
      await c.sendCode();
      c.code.text = '123';
      c.useDifferentEmail();
      expect(c.sent.value, isFalse);
      expect(c.code.text, isEmpty);
    });
  });
}
