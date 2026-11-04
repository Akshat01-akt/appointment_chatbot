import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/app/data/models/patient_model.dart';
import 'package:ai_receptionist/app/modules/booking/controllers/booking_controller.dart';
import 'package:ai_receptionist/app/services/session_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import '../support.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(initTimeZones);

  late FakeAdapter adapter;
  Reply Function(String path)? bookReply;

  Future<BookingController> start() async {
    bookReply = null;
    adapter = await startServices((r) {
      if (r.path.endsWith('/availability')) {
        return ok([
          {'staff_id': 'd1', 'start_at': DateTime.utc(2026, 11, 5, 10, 30).toIso8601String()},
          {'staff_id': 'd1', 'start_at': DateTime.utc(2026, 11, 5, 11, 0).toIso8601String()},
        ]);
      }
      if (r.path.endsWith('/patient/appointments')) return bookReply?.call(r.path) ?? ok(visitJson());
      return ok(catalogJson());
    });
    chooseClinic();
    return Get.put(BookingController());
  }

  void signIn() => Get.find<SessionService>().me.value = const PatientMe(email: 'p@x.com', name: 'Priya Shah');

  test('starts on the first step with nothing chosen', () async {
    final c = await start();
    expect(c.step.value, 0);
    expect(c.service, isNull);
    expect(c.ready, isFalse);
  });

  test('choosing a treatment moves to the doctor step and lists only its doctors', () async {
    final c = await start();
    c.pickService('s1');
    expect(c.step.value, 1);
    expect(c.eligible.map((d) => d.id), ['d1']);
    expect(c.doctorLabel, 'Any available doctor');
  });

  test('choosing a treatment nobody offers leaves no doctors to pick', () async {
    final c = await start();
    c.pickService('s2');
    expect(c.eligible, isEmpty);
  });

  test('choosing a doctor opens the day step and loads times for the first open day', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    expect(c.step.value, 2);
    expect(c.day.value, c.days.first.ymd);
    expect(c.slots.value.data, hasLength(2));
    final ask = adapter.requests.firstWhere((r) => r.path.endsWith('/availability'));
    expect(ask.queryParameters['staff_id'], 'd1');
  });

  test('"any doctor" asks for times without a doctor filter', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('any');
    await until(() => c.slots.value.data != null);
    final ask = adapter.requests.firstWhere((r) => r.path.endsWith('/availability'));
    expect(ask.queryParameters.containsKey('staff_id'), isFalse);
  });

  test('picking a time moves to details and fills the summary', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickSlot(c.slots.value.data!.first);
    expect(c.step.value, 3);
    expect(c.whenLabel, contains('4:00 pm'));
  });

  test('confirming needs a time, a sign-in, a name and consent', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickSlot(c.slots.value.data!.first);
    expect(c.ready, isFalse); // not signed in
    signIn();
    expect(c.ready, isFalse); // no consent
    c.consent.value = true;
    expect(c.ready, isTrue); // the account's name is used
    c.name.text = '   ';
    expect(c.fullName, 'Priya Shah');
  });

  test('a time taken meanwhile sends the patient back to pick another', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickSlot(c.slots.value.data!.first);
    signIn();
    c.consent.value = true;
    bookReply = (_) => apiFail(409, 'slot_unavailable', 'x');
    await c.confirm();
    expect(c.error.value, 'That time was just taken. Pick another time.');
    expect(c.step.value, 2);
    expect(c.start.value, isNull);
    expect(c.busy.value, isFalse);
  });

  test('one visit per day is explained', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickSlot(c.slots.value.data!.first);
    signIn();
    c.consent.value = true;
    bookReply = (_) => apiFail(409, 'one_per_day', 'x');
    await c.confirm();
    expect(c.error.value, contains('already have a visit that day'));
  });

  test('an expired sign-in asks to sign in again and signs the patient out', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickSlot(c.slots.value.data!.first);
    signIn();
    c.consent.value = true;
    bookReply = (_) => apiFail(401, 'not_signed_in', 'x');
    await c.confirm();
    expect(c.error.value, contains('sign-in expired'));
    expect(Get.find<SessionService>().signedIn, isFalse);
  });

  test('too many attempts and offline each get their own message', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickSlot(c.slots.value.data!.first);
    signIn();
    c.consent.value = true;
    bookReply = (_) => apiFail(429, 'rate_limited', 'x');
    await c.confirm();
    expect(c.error.value, contains('Too many attempts'));
    adapter.offline = true;
    await c.confirm();
    expect(c.error.value, contains('Could not reach the server'));
  });

  test('changing the treatment clears the later choices', () async {
    final c = await start();
    c.pickService('s1');
    c.pickDoctor('d1');
    await until(() => c.slots.value.data != null);
    c.pickService('s1');
    expect(c.day.value, isNull);
    expect(c.start.value, isNull);
    expect(c.doctorId.value, 'any');
    expect(c.step.value, 1);
  });
}
