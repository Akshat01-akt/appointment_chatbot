import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/forgot_controller.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/invitation_controller.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/login_controller.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/register_controller.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/reset_controller.dart';
import 'package:ai_receptionist/staff/modules/auth/controllers/verify_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('login', () {
    test('shows a message under each empty field and sends nothing', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic);
      final c = Get.put(LoginController());
      await c.submit();
      expect(c.fieldError('email'), isNotNull);
      expect(c.fieldError('password'), 'Enter your password.');
      expect(clinic.sent('POST /auth/login'), isEmpty);
    });

    test('a message under a field goes away as soon as the person types in that field', () async {
      await startStaff(FakeClinic(signedIn: false));
      final c = Get.put(LoginController());
      await c.submit();
      expect(c.fieldErrors.keys, containsAll(['email', 'password']));
      c.email.text = 'a';
      expect(c.fieldError('email'), isNull);
      expect(c.fieldError('password'), isNotNull); // the other field keeps its message
      c.password.text = 'x';
      expect(c.fieldError('password'), isNull);
    });

    test('a bad email is caught before the server is asked', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic);
      final c = Get.put(LoginController());
      c.email.text = 'nope';
      c.password.text = 'whatever';
      await c.submit();
      expect(c.fieldError('email'), 'Enter a valid email address.');
      expect(clinic.sent('POST /auth/login'), isEmpty);
    });

    test('wrong credentials show the server message and stay on the form', () async {
      final clinic = FakeClinic(signedIn: false)..on('POST /auth/login', (_) => apiFail(401, 'invalid_credentials', 'Wrong email or password.'));
      await startStaff(clinic);
      final c = Get.put(LoginController());
      c.email.text = 'asha@clinic.test';
      c.password.text = 'wrong-password';
      await c.submit();
      expect(c.error.value, 'Wrong email or password.');
      expect(c.busy.value, isFalse);
    });

    test('too many attempts shows the rate-limit message', () async {
      final clinic = FakeClinic(signedIn: false)..on('POST /auth/login', (_) => apiFail(429, 'rate_limited', 'Too many attempts. Try again later.'));
      await startStaff(clinic);
      final c = Get.put(LoginController());
      c.email.text = 'asha@clinic.test';
      c.password.text = 'x';
      await c.submit();
      expect(c.error.value, 'Too many attempts. Try again later.');
    });

    test('offline on a localhost address explains that localhost only works on the computer', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic);
      clinic.adapter.offline = true;
      final c = Get.put(LoginController());
      c.email.text = 'asha@clinic.test';
      c.password.text = 'x';
      await c.submit();
      expect(c.error.value, contains('only means something on the computer itself'));
    });

    test('offline on a network address names the address and suggests checking Wi-Fi', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic, saved: {'server_origin': 'http://192.168.1.20:3000'});
      clinic.adapter.offline = true;
      final c = Get.put(LoginController());
      c.email.text = 'asha@clinic.test';
      c.password.text = 'x';
      await c.submit();
      expect(c.error.value, contains('Could not reach http://192.168.1.20:3000'));
      expect(c.error.value, contains('same Wi-Fi'));
    });
  });

  group('register', () {
    test('a new clinic needs a clinic name, a name, an email and a 12-character password', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic);
      final c = Get.put(RegisterController());
      await c.submit();
      expect(c.fieldErrors.keys, containsAll(['clinic', 'name', 'email', 'password']));
      expect(clinic.sent('POST /auth/register'), isEmpty);
    });

    test('a short password is refused with the rule', () async {
      await startStaff(FakeClinic(signedIn: false));
      final c = Get.put(RegisterController());
      c.clinicName.text = 'Glow Clinic';
      c.fullName.text = 'Asha';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'short';
      await c.submit();
      expect(c.fieldError('password'), 'Use at least 12 characters.');
    });

    test('an unknown time zone is refused', () async {
      await startStaff(FakeClinic(signedIn: false));
      final c = Get.put(RegisterController());
      c.clinicName.text = 'Glow Clinic';
      c.fullName.text = 'Asha';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'a-long-password-1';
      c.timezone.text = 'Mars/Base';
      await c.submit();
      expect(c.fieldError('timezone'), isNotNull);
    });

    test('someone invited to a clinic does not need a clinic name', () async {
      await startStaff(FakeClinic(signedIn: false));
      final c = Get.put(RegisterController());
      c.invited.value = true;
      c.fullName.text = 'Asha';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'short';
      await c.submit();
      expect(c.fieldErrors.containsKey('clinic'), isFalse);
      expect(c.fieldErrors.containsKey('password'), isTrue);
    });

    test('an email that is already registered shows the server message', () async {
      final clinic = FakeClinic(signedIn: false)..on('POST /auth/register', (_) => apiFail(409, 'email_taken', 'That email is already registered.'));
      await startStaff(clinic);
      final c = Get.put(RegisterController());
      c.clinicName.text = 'Glow Clinic';
      c.fullName.text = 'Asha';
      c.email.text = 'asha@clinic.test';
      c.password.text = 'a-long-password-1';
      await c.submit();
      expect(c.error.value, 'That email is already registered.');
    });
  });

  group('forgot and reset password', () {
    test('forgot: needs a valid email', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic);
      final c = Get.put(ForgotController());
      c.email.text = 'nope';
      await c.submit();
      expect(c.fieldError('email'), isNotNull);
      expect(clinic.sent('POST /auth/forgot-password'), isEmpty);
    });

    test('forgot: a failure from the server is shown', () async {
      final clinic = FakeClinic(signedIn: false)..on('POST /auth/forgot-password', (_) => apiFail(429, 'rate_limited', 'Slow down.'));
      await startStaff(clinic);
      final c = Get.put(ForgotController());
      c.email.text = 'asha@clinic.test';
      await c.submit();
      expect(c.error.value, 'Slow down.');
    });

    test('reset: validates email, code and the new password', () async {
      final clinic = FakeClinic(signedIn: false);
      await startStaff(clinic);
      final c = Get.put(ResetController());
      await c.submit();
      expect(c.fieldErrors.keys, containsAll(['email', 'code', 'password']));
      expect(clinic.sent('POST /auth/reset-password'), isEmpty);
    });

    test('reset: a wrong or expired code shows the reason', () async {
      final clinic = FakeClinic(signedIn: false)..on('POST /auth/reset-password', (_) => apiFail(400, 'invalid_code', 'That code is wrong or has expired.'));
      await startStaff(clinic);
      final c = Get.put(ResetController());
      c.email.text = 'asha@clinic.test';
      c.code.text = '123456';
      c.password.text = 'a-new-long-password';
      await c.submit();
      expect(c.error.value, 'That code is wrong or has expired.');
      expect(clinic.lastBody('POST /auth/reset-password'), {'email': 'asha@clinic.test', 'code': '123456', 'new_password': 'a-new-long-password'});
    });
  });

  group('verify email', () {
    test('a code that is not six digits is refused before sending', () async {
      final clinic = FakeClinic(verified: false);
      await startStaff(clinic);
      final c = Get.put(VerifyController());
      c.code.text = '12';
      await c.submit();
      expect(c.fieldError('code'), 'Enter the 6-digit code.');
      expect(clinic.sent('POST /auth/verify-email'), isEmpty);
    });

    test('the code is sent with the signed-in email', () async {
      final clinic = FakeClinic(verified: false)..on('POST /auth/verify-email', (_) => apiFail(400, 'invalid_code', 'Wrong code.'));
      await startStaff(clinic);
      final c = Get.put(VerifyController());
      c.code.text = '123456';
      await c.submit();
      expect(clinic.lastBody('POST /auth/verify-email'), {'email': 'asha@clinic.test', 'code': '123456'});
      expect(c.error.value, 'Wrong code.');
    });

    test('asking for a new code says where it went', () async {
      final clinic = FakeClinic(verified: false);
      await startStaff(clinic);
      final c = Get.put(VerifyController());
      await c.resend();
      expect(c.notice.value, 'We sent a new code to asha@clinic.test.');
    });
  });

  group('joining a clinic by invitation', () {
    test('needs a link or token', () async {
      final clinic = FakeClinic(memberships: const []);
      await startStaff(clinic);
      final c = Get.put(InvitationController());
      c.link.text = 'nonsense';
      await c.submit();
      expect(c.fieldError('link'), isNotNull);
      expect(clinic.sent('POST /invitations/accept'), isEmpty);
    });

    test('a pasted link sends just the token', () async {
      final clinic = FakeClinic(memberships: const [])..on('POST /invitations/accept', (_) => apiFail(400, 'invalid_invitation', 'This invitation is not valid for your email.'));
      await startStaff(clinic);
      final c = Get.put(InvitationController());
      c.link.text = 'https://app.example.com/accept-invitation?token=abcDEF1234567890xyz';
      await c.submit();
      expect(clinic.lastBody('POST /invitations/accept'), {'token': 'abcDEF1234567890xyz'});
      expect(c.error.value, 'This invitation is not valid for your email.');
    });
  });

  test('an unknown role from the server gets the least access', () async {
    final auth = await startStaff(FakeClinic(memberships: [
      {'organization_id': 'o1', 'organization_name': 'Glow', 'organization_slug': 'glow', 'role': 'mystery'},
    ]));
    expect(auth.role, Role.receptionist);
    expect(auth.can(Area.services), isFalse);
  });
}
