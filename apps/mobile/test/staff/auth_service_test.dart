import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/routes/guards.dart';
import 'package:ai_receptionist/staff/routes/staff_routes.dart';
import 'package:ai_receptionist/staff/services/auth_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('who is signed in', () {
    test('no session means signed out, and the app knows it has checked', () async {
      final auth = await startStaff(FakeClinic(signedIn: false));
      expect(auth.signedIn, isFalse);
      expect(auth.ready.value, isTrue);
      expect(routeFor(auth), StaffRoutes.login);
    });

    test('a session in one clinic picks that clinic and role at once', () async {
      final auth = await startStaff(FakeClinic(role: Role.receptionist));
      expect(auth.signedIn, isTrue);
      expect(auth.active.value?.organizationName, 'Glow Clinic');
      expect(auth.role, Role.receptionist);
      expect(routeFor(auth), StaffRoutes.home);
    });

    test('the clinic is sent with every following request', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      await Get.find<AuthService>().api.send('GET', '/services');
      expect(clinic.sent('GET /services').single.headers['X-Organization-ID'], 'o1');
    });

    test('no memberships means the person must join a clinic first', () async {
      final auth = await startStaff(FakeClinic(memberships: const []));
      expect(auth.hasNoClinic, isTrue);
      expect(routeFor(auth), StaffRoutes.invitation);
    });

    test('several clinics and none chosen means choose one', () async {
      final auth = await startStaff(FakeClinic(memberships: [membershipJson(Role.owner, id: 'o1', name: 'Glow'), membershipJson(Role.doctor, id: 'o2', name: 'Dental')]));
      expect(auth.needsClinicChoice, isTrue);
      expect(auth.active.value, isNull);
      expect(routeFor(auth), StaffRoutes.chooseClinic);
    });

    test('choosing a clinic sets its role and header, and is remembered', () async {
      final clinic = FakeClinic(memberships: [membershipJson(Role.owner, id: 'o1', name: 'Glow'), membershipJson(Role.doctor, id: 'o2', name: 'Dental')]);
      final auth = await startStaff(clinic);
      await auth.selectClinic(auth.memberships.last);
      expect(auth.role, Role.doctor);
      expect(routeFor(auth), StaffRoutes.home);
      await auth.api.send('GET', '/services');
      expect(clinic.sent('GET /services').last.headers['X-Organization-ID'], 'o2');
    });

    test('a remembered clinic is picked again on the next start', () async {
      final clinic = FakeClinic(memberships: [membershipJson(Role.owner, id: 'o1', name: 'Glow'), membershipJson(Role.doctor, id: 'o2', name: 'Dental')]);
      final auth = await startStaff(clinic, saved: {'staff_organization_id': 'o2'});
      expect(auth.active.value?.organizationId, 'o2');
      expect(auth.needsClinicChoice, isFalse);
    });

    test('a remembered clinic the person no longer belongs to is ignored', () async {
      final clinic = FakeClinic(memberships: [membershipJson(Role.owner, id: 'o1', name: 'Glow'), membershipJson(Role.doctor, id: 'o2', name: 'Dental')]);
      final auth = await startStaff(clinic, saved: {'staff_organization_id': 'gone'});
      expect(auth.needsClinicChoice, isTrue);
    });

    test('an unverified email is known, and does not block the app', () async {
      final auth = await startStaff(FakeClinic(verified: false));
      expect(auth.emailVerified, isFalse);
      expect(routeFor(auth), StaffRoutes.home);
    });

    test('can() follows the role', () async {
      final doctor = await startStaff(FakeClinic(role: Role.doctor));
      expect(doctor.can(Area.appointments), isTrue);
      expect(doctor.can(Area.services), isFalse);
      expect(doctor.has(Permission.conversationsRead), isFalse);
    });
  });

  group('signing in and out', () {
    test('a good login stores the session and loads who it is', () async {
      final clinic = FakeClinic(signedIn: false);
      final auth = await startStaff(clinic);
      clinic.on('POST /auth/login', (_) {
        clinic.signedIn = true; // the server now has a session cookie for this client
        return ok(userJson());
      });
      await auth.signIn('asha@clinic.test', 'a-long-password-1');
      expect(auth.signedIn, isTrue);
      expect(clinic.lastBody('POST /auth/login'), {'email': 'asha@clinic.test', 'password': 'a-long-password-1'});
    });

    test('a wrong password is an error, not an expired session', () async {
      final clinic = FakeClinic(signedIn: false);
      final auth = await startStaff(clinic);
      var ended = false;
      auth.onSignedOut = () => ended = true;
      clinic.on('POST /auth/login', (_) => apiFail(401, 'invalid_credentials', 'Wrong email or password.'));
      await expectLater(auth.signIn('asha@clinic.test', 'nope'), throwsA(predicate((Object e) => e.toString() == 'Wrong email or password.')));
      expect(ended, isFalse);
      expect(auth.signedIn, isFalse);
    });

    test('registering sends the clinic name and time zone', () async {
      final clinic = FakeClinic(signedIn: false);
      final auth = await startStaff(clinic);
      clinic.on('POST /auth/register', (_) {
        clinic.signedIn = true;
        return ok(userJson());
      });
      await auth.register(email: 'a@b.test', password: 'a-long-password-1', fullName: 'Asha', organizationName: 'Glow', timezone: 'Asia/Kolkata');
      expect(clinic.lastBody('POST /auth/register'), {'email': 'a@b.test', 'password': 'a-long-password-1', 'full_name': 'Asha', 'organization_name': 'Glow', 'timezone': 'Asia/Kolkata'});
    });

    test('registering to join an invitation sends no clinic name', () async {
      final clinic = FakeClinic(signedIn: false);
      final auth = await startStaff(clinic);
      clinic.on('POST /auth/register', (_) => ok(userJson()));
      await auth.register(email: 'a@b.test', password: 'a-long-password-1', fullName: 'Asha', timezone: 'Asia/Kolkata');
      expect(clinic.lastBody('POST /auth/register').containsKey('organization_name'), isFalse);
    });

    test('signing out clears the person and the clinic header', () async {
      final clinic = FakeClinic();
      final auth = await startStaff(clinic);
      await auth.signOut();
      expect(auth.signedIn, isFalse);
      expect(auth.active.value, isNull);
      await auth.api.send('GET', '/services');
      expect(clinic.sent('GET /services').last.headers.containsKey('X-Organization-ID'), isFalse);
    });

    test('signing out works even when the server cannot be reached', () async {
      final clinic = FakeClinic();
      final auth = await startStaff(clinic);
      clinic.adapter.offline = true;
      await auth.signOut();
      expect(auth.signedIn, isFalse);
    });
  });

  group('a session that ends in the middle of use', () {
    test('a 401 from any call signs the person out and tells the app', () async {
      final clinic = FakeClinic();
      final auth = await startStaff(clinic);
      var ended = 0;
      auth.onSignedOut = () => ended++;
      clinic.on('GET /services', (_) => apiFail(401, 'not_signed_in', 'Log in to continue.'));
      await expectLater(auth.api.send('GET', '/services'), throwsA(anything));
      expect(auth.signedIn, isFalse);
      expect(ended, 1);
      expect(routeFor(auth), StaffRoutes.login);
    });

    test('losing the network keeps the person signed in', () async {
      final clinic = FakeClinic();
      final auth = await startStaff(clinic);
      clinic.adapter.offline = true;
      await auth.refresh();
      expect(auth.signedIn, isTrue);
    });

    test('a 403 (not allowed) is an error, not a sign-out', () async {
      final clinic = FakeClinic(role: Role.doctor);
      final auth = await startStaff(clinic);
      clinic.on('GET /services', (_) => apiFail(403, 'forbidden', 'Not allowed.'));
      await expectLater(auth.api.send('GET', '/services'), throwsA(anything));
      expect(auth.signedIn, isTrue);
    });
  });

  group('routing', () {
    test('signed out goes to login before anything else', () async {
      expect(routeFor(await startStaff(FakeClinic(signedIn: false))), StaffRoutes.login);
    });

    test('signed in with a clinic goes home', () async {
      expect(routeFor(await startStaff(FakeClinic())), StaffRoutes.home);
    });
  });
}
