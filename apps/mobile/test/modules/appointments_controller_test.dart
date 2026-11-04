import 'package:ai_receptionist/app/data/models/patient_model.dart';
import 'package:ai_receptionist/app/modules/appointments/controllers/appointments_controller.dart';
import 'package:ai_receptionist/app/services/session_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../support.dart';

Map<String, dynamic> visit(String id, {required Duration from, String status = 'confirmed'}) {
  final start = DateTime.now().toUtc().add(from);
  return {...visitJson(id: id, status: status), 'start_at': start.toIso8601String(), 'end_at': start.add(const Duration(minutes: 30)).toIso8601String()};
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late FakeAdapter adapter;

  Future<AppointmentsController> start({Reply Function()? list}) async {
    adapter = await startServices((r) {
      if (r.path.endsWith('/patient/appointments')) {
        return list?.call() ??
            ok([
              visit('later', from: const Duration(days: 5)),
              visit('soon', from: const Duration(days: 1)),
              visit('old', from: const Duration(days: -3)),
              visit('gone', from: const Duration(days: 2), status: 'cancelled'),
            ]);
      }
      return ok(catalogJson());
    });
    chooseClinic();
    return Get.put(AppointmentsController());
  }

  void signIn() => Get.find<SessionService>().me.value = const PatientMe(email: 'p@x.com', name: 'Priya');

  test('signed out shows nothing and asks nothing of the server', () async {
    final c = await start();
    await c.load();
    expect(c.visits, isEmpty);
    expect(adapter.requests.where((r) => r.path.endsWith('/patient/appointments')), isEmpty);
  });

  test('signing in loads the visits', () async {
    final c = await start();
    signIn();
    await until(() => c.visits.isNotEmpty);
    expect(c.visits, hasLength(4));
  });

  test('upcoming is confirmed future visits, soonest first; the rest are earlier', () async {
    final c = await start();
    signIn();
    await until(() => c.visits.isNotEmpty);
    expect(c.upcoming.map((v) => v.id), ['soon', 'later']);
    expect(c.past.map((v) => v.id), containsAll(['old', 'gone']));
    expect(c.past.map((v) => v.id), isNot(contains('soon')));
  });

  test('a visit changing elsewhere (booked or by chat) reloads the list', () async {
    final c = await start();
    signIn();
    await until(() => c.visits.isNotEmpty);
    c.visits.clear();
    Get.find<SessionService>().visitsChanged.value++;
    await until(() => c.visits.isNotEmpty);
    expect(c.visits, isNotEmpty);
  });

  test('an expired session signs the patient out instead of showing an error', () async {
    final c = await start(list: () => apiFail(401, 'not_signed_in', 'x'));
    signIn();
    await until(() => !Get.find<SessionService>().signedIn);
    expect(Get.find<SessionService>().signedIn, isFalse);
    expect(c.error.value, isNull);
  });

  test('another failure is shown and the spinner stops', () async {
    final c = await start(list: () => apiFail(500, 'boom', 'The server is down.'));
    signIn();
    await until(() => c.error.value != null);
    expect(c.error.value, 'The server is down.');
    expect(c.loading.value, isFalse);
  });
}
