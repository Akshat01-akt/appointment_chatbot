import 'dart:async';

import 'package:ai_receptionist/app/data/models/patient_model.dart';
import 'package:ai_receptionist/app/services/clinic_service.dart';
import 'package:ai_receptionist/app/services/push_service.dart';
import 'package:ai_receptionist/app/services/session_service.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:ai_receptionist/main.dart';
import 'package:ai_receptionist/staff/data/providers/clinic_repository.dart';
import 'package:ai_receptionist/staff/modules/notifications/controllers/notifications_controller.dart';
import 'package:ai_receptionist/staff/modules/shell/controllers/shell_controller.dart';
import 'package:ai_receptionist/staff/services/auth_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

class FakeGateway implements PushGateway {
  FakeGateway({this.allowed = true, this.value = 'fcm-token-aaaaaaaaaaaaaaaa'});

  final bool allowed;
  String? value;
  var starts = 0;
  final refresh = StreamController<String>.broadcast();
  final foreground = StreamController<PushNote>.broadcast();

  @override
  Future<bool> init() async {
    starts++;
    return allowed;
  }

  @override
  Future<String?> token() async => value;

  @override
  Stream<String> get onTokenRefresh => refresh.stream;

  @override
  Stream<PushNote> get onForeground => foreground.stream;
}

Map<String, dynamic> noteJson(
  String id, {
  bool read = false,
  String title = 'New appointment',
}) => {
  'id': id,
  'kind': 'appointment.booked',
  'title': title,
  'body': 'Priya Shah - Consultation (booked).',
  'link': '/dashboard/calendar',
  'created_at': '2026-11-05T09:00:00Z',
  'read': read,
};

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  /// Staff services plus the patient ones, wired the way `initServices` wires them.
  Future<(FakeClinic, FakeGateway, PushService, SessionService, AuthService)>
  start({FakeGateway? gateway, bool signedIn = false}) async {
    final clinic = FakeClinic(signedIn: signedIn);
    clinic
      ..on('POST /auth/login', (_) {
        clinic.signedIn = true;
        return ok(<String, Object>{});
      })
      ..on('GET /notifications/unread-count', (_) => ok({'count': 2}))
      ..on(
        'GET /notifications',
        (_) => ok({
          'items': [
            noteJson('n1'),
            noteJson('n2', read: true, title: 'Cancelled'),
          ],
          'next_cursor': null,
        }),
      );
    final auth = await startStaff(clinic, refresh: false);
    final store = Get.find<StorageService>();
    final patientClinic = Get.put(
      ClinicService(Get.find(), store),
      permanent: true,
    );
    patientClinic.slug.value = 'glow';
    final session = Get.put(SessionService(patientClinic), permanent: true);
    final fake = gateway ?? FakeGateway();
    final push = PushService(fake);
    connectPush(
      push,
      session: session,
      clinic: patientClinic,
      auth: auth,
      repo: Get.find<ClinicRepository>(),
    );
    return (clinic, fake, push, session, auth);
  }

  Future<void> settle() =>
      Future<void>.delayed(const Duration(milliseconds: 30));

  test('a staff member signing in registers this phone for push', () async {
    final (clinic, fake, _, _, auth) = await start();
    expect(clinic.sent('PUT /notifications/devices'), isEmpty);
    await auth.signIn('asha@clinic.test', 'a long password');
    await settle();
    expect(fake.starts, 1);
    expect(clinic.lastBody('PUT /notifications/devices'), {
      'token': 'fcm-token-aaaaaaaaaaaaaaaa',
      'platform': 'android',
    });
  });

  test('a patient signing in registers this phone for that clinic', () async {
    final (clinic, _, _, session, _) = await start();
    session.me.value = const PatientMe(
      email: 'priya@example.com',
      name: 'Priya',
    );
    await settle();
    expect(clinic.lastBody('PUT /public/glow/patient/device'), {
      'token': 'fcm-token-aaaaaaaaaaaaaaaa',
      'platform': 'android',
    });
  });

  test('a refused permission sends nothing and nothing breaks', () async {
    final (clinic, fake, push, _, auth) = await start(
      gateway: FakeGateway(allowed: false),
    );
    await auth.signIn('asha@clinic.test', 'a long password');
    await settle();
    expect(fake.starts, 1);
    expect(push.enabled.value, isFalse);
    expect(clinic.sent('PUT /notifications/devices'), isEmpty);
    expect(auth.signedIn, isTrue);
  });

  test('a new token from Firebase is sent to the server', () async {
    final (clinic, fake, _, _, auth) = await start();
    await auth.signIn('asha@clinic.test', 'a long password');
    await settle();
    fake.refresh.add('fcm-token-bbbbbbbbbbbbbbbb');
    await settle();
    expect(
      clinic
          .sent('PUT /notifications/devices')
          .map((r) => (r.data as Map)['token']),
      ['fcm-token-aaaaaaaaaaaaaaaa', 'fcm-token-bbbbbbbbbbbbbbbb'],
    );
  });

  test(
    'signing out stops pushes to this phone first, and a server error does not block it',
    () async {
      final (clinic, _, _, _, auth) = await start();
      await auth.signIn('asha@clinic.test', 'a long password');
      await settle();
      clinic.on(
        'POST /notifications/devices/remove',
        (_) => apiFail(500, 'server_error', 'oops'),
      );
      await auth.signOut();
      expect(clinic.sent('POST /notifications/devices/remove'), hasLength(1));
      expect(auth.signedIn, isFalse);
    },
  );

  test(
    'a server that cannot be reached when registering does not break sign in',
    () async {
      final (clinic, _, _, _, auth) = await start();
      clinic.on(
        'PUT /notifications/devices',
        (_) => apiFail(503, 'unavailable', 'down'),
      );
      await auth.signIn('asha@clinic.test', 'a long password');
      await settle();
      expect(auth.signedIn, isTrue);
    },
  );

  test('a message while the app is open is passed on', () async {
    final (_, fake, push, _, auth) = await start();
    await auth.signIn('asha@clinic.test', 'a long password');
    await settle();
    fake.foreground.add(
      const PushNote(
        title: 'New appointment',
        body: 'Open the app',
        link: '/dashboard/calendar',
      ),
    );
    await settle();
    expect(push.latest.value?.title, 'New appointment');
  });

  test('the notification list loads, marks one read and then all', () async {
    final (clinic, _, _, _, auth) = await start(signedIn: true);
    await auth.refresh();
    final c = Get.put(NotificationsController());
    await until(() => !c.loading.value);
    expect(c.items.map((n) => n.id), ['n1', 'n2']);
    expect(c.unread, 1);
    await c.open(c.items.first);
    expect(clinic.sent('POST /notifications/n1/read'), hasLength(1));
    expect(c.unread, 0);
    await c.readAll();
    expect(clinic.sent('POST /notifications/read-all'), hasLength(1));
  });

  test(
    'the shell badge counts unread notifications and refreshes when a push arrives',
    () async {
      final (clinic, fake, _, _, auth) = await start(signedIn: true);
      await auth.refresh();
      final shell = Get.put(ShellController());
      await until(() => shell.unread.value == 2);
      expect(shell.unread.value, 2);
      clinic.on('GET /notifications/unread-count', (_) => ok({'count': 3}));
      fake.foreground.add(const PushNote(title: 't', body: 'b'));
      await until(() => shell.unread.value == 3);
      expect(shell.unread.value, 3);
      shell.onClose();
    },
  );
}
