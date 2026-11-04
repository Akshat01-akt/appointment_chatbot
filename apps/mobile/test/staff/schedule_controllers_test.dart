import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/staff/core/clinic_time.dart';
import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/data/models/clinic_models.dart';
import 'package:ai_receptionist/staff/modules/calendar/controllers/calendar_controller.dart';
import 'package:ai_receptionist/staff/modules/calendar/controllers/new_appointment_controller.dart';
import 'package:ai_receptionist/staff/modules/overview/controllers/overview_controller.dart';
import 'package:ai_receptionist/staff/modules/services/controllers/service_form_controller.dart';
import 'package:ai_receptionist/staff/modules/services/controllers/services_controller.dart';
import 'package:ai_receptionist/staff/modules/staff/controllers/staff_controller.dart';
import 'package:ai_receptionist/staff/modules/staff/controllers/staff_detail_controller.dart';
import 'package:ai_receptionist/staff/modules/staff/controllers/staff_form_controller.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:get/get.dart';

import 'support.dart';

const zone = 'Asia/Kolkata';

DateTime nextWeekMondayAt10() {
  final monday = clinicWeekStart(DateTime.now(), zone);
  return startOf(zone, addClinicDays(monday, 7)).add(const Duration(hours: 10));
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(initTimeZones);

  group('overview', () {
    test('counts today and this week, services, staff, and lists what is coming up', () async {
      final now = DateTime.now();
      final clinic = FakeClinic()
        ..on('GET /appointments', (_) => ok([
              appointmentJson(id: 'now', start: now),
              appointmentJson(id: 'later', start: nextWeekMondayAt10(), customer: 'Rahul'),
              appointmentJson(id: 'gone', start: now, status: 'cancelled'),
            ]))
        ..on('GET /services', (_) => ok([serviceJson(), serviceJson(id: 's2', name: 'Old', active: false)]))
        ..on('GET /staff', (_) => ok([staffJson(), staffJson(id: 'd2', name: 'Off Duty', active: false)]));
      await startStaff(clinic);
      final c = Get.put(OverviewController());
      await until(() => !c.loading.value);
      expect(c.today.value, 1); // the cancelled one is not counted
      expect(c.thisWeek.value, 1);
      expect(c.activeServices.value, 1);
      expect(c.activeStaff.value, 1);
      expect(c.upcoming.map((a) => a.id), ['now', 'later']);
    });

    test('an owner sees the setup steps, and they tick off as things are done', () async {
      final clinic = FakeClinic()
        ..on('GET /staff/d1/availability', (_) => ok({'rules': [{'weekday': 0, 'start_time': '09:00:00', 'end_time': '17:00:00'}]}));
      await startStaff(clinic);
      final c = Get.put(OverviewController());
      await until(() => !c.loading.value);
      expect(c.setup, hasLength(4));
      expect(c.setup.every((s) => s.done), isTrue); // services, doctor, hours, published receptionist
      expect(c.setupComplete, isTrue);
    });

    test('setup shows what is missing', () async {
      final clinic = FakeClinic()
        ..on('GET /services', (_) => ok(<Object>[]))
        ..on('GET /receptionist', (_) => ok({'name': 'Maya', 'greeting': 'Hi', 'tone': 'friendly', 'language': 'en', 'fallback_message': 'x', 'handoff_instructions': null, 'status': 'draft', 'published_at': null}));
      await startStaff(clinic);
      final c = Get.put(OverviewController());
      await until(() => !c.loading.value);
      expect(c.setup.where((s) => !s.done).map((s) => s.title), contains('Add what patients can book'));
      expect(c.setup.where((s) => !s.done).map((s) => s.title), contains('Publish your receptionist'));
      expect(c.setupComplete, isFalse);
    });

    test('roles that cannot change services never see setup (and no extra calls are made)', () async {
      final clinic = FakeClinic(role: Role.receptionist);
      await startStaff(clinic);
      final c = Get.put(OverviewController());
      await until(() => !c.loading.value);
      expect(c.setup, isEmpty);
      expect(clinic.sent('GET /receptionist'), isEmpty);
    });

    test('a failed load shows the message and stops loading', () async {
      final clinic = FakeClinic()..on('GET /appointments', (_) => apiFail(500, 'boom', 'The server had a problem.'));
      await startStaff(clinic);
      final c = Get.put(OverviewController());
      await until(() => !c.loading.value);
      expect(c.error.value, 'The server had a problem.');
    });
  });

  group('calendar', () {
    test('opens on this week with today selected', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(CalendarController());
      await until(() => !c.loading.value && c.weekStart.value != null);
      expect(c.weekDays, hasLength(7));
      expect(c.selected.value, clinicDate(DateTime.now(), zone));
      expect(c.weekDays, contains(c.selected.value));
      expect(c.isToday(c.selected.value!), isTrue);
    });

    test('cancelled appointments are hidden, and the doctor filter narrows the day', () async {
      final now = DateTime.now();
      final clinic = FakeClinic()
        ..on('GET /appointments', (_) => ok([
              appointmentJson(id: 'a', start: now),
              appointmentJson(id: 'b', start: now, status: 'cancelled'),
              {...appointmentJson(id: 'c', start: now), 'staff_id': 'd2', 'staff_name': 'Dev'},
            ]));
      await startStaff(clinic);
      final c = Get.put(CalendarController());
      await until(() => !c.loading.value && c.appointments.isNotEmpty);
      expect(c.selectedDay.map((a) => a.id), unorderedEquals(['a', 'c']));
      c.setStaff('d2');
      expect(c.selectedDay.map((a) => a.id), ['c']);
    });

    test('moving to the next week asks for that week', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(CalendarController());
      await until(() => !c.loading.value && c.weekStart.value != null);
      final first = c.weekStart.value!;
      await c.shiftWeek(1);
      expect(c.weekStart.value, addClinicDays(first, 7));
      final asks = clinic.sent('GET /appointments');
      expect(asks.length, greaterThanOrEqualTo(2));
      expect(asks.last.queryParameters['from'], startOf(zone, addClinicDays(first, 7)).toIso8601String());
    });

    test('Today brings the week and the day back', () async {
      await startStaff(FakeClinic());
      final c = Get.put(CalendarController());
      await until(() => !c.loading.value && c.weekStart.value != null);
      await c.shiftWeek(2);
      await c.goToday();
      expect(c.selected.value, clinicDate(DateTime.now(), zone));
    });

    test('roles that may book appointments can edit; others cannot', () async {
      await startStaff(FakeClinic(role: Role.doctor));
      expect(Get.put(CalendarController()).canEdit, isTrue);
    });

    test('moving an appointment: times load for the doctor, a taken time reloads and explains', () async {
      final now = DateTime.now();
      final clinic = FakeClinic()
        ..on('GET /availability', (_) => ok([{'staff_id': 'd1', 'start_at': now.toUtc().add(const Duration(days: 1)).toIso8601String(), 'end_at': now.toUtc().add(const Duration(days: 1, minutes: 30)).toIso8601String()}]))
        ..on('POST /appointments/a1/reschedule', (_) => apiFail(409, 'slot_unavailable', 'taken'));
      await startStaff(clinic);
      final sheet = Get.put(AppointmentSheetController(Appointment.fromJson(appointmentJson(start: now)), zone, canEdit: true));
      await sheet.pickDay(sheet.days.first.ymd);
      expect(sheet.slots.value.data, hasLength(1));
      expect(clinic.sent('GET /availability').last.queryParameters['staff_id'], 'd1');
      sheet.chosen.value = sheet.slots.value.data!.first;
      await sheet.confirmMove();
      expect(sheet.error.value, 'That time was just taken. Pick another time.');
      expect(clinic.sent('GET /availability').length, 2); // reloaded
      expect(sheet.busy.value, isFalse);
    });
  });

  group('new appointment', () {
    Future<NewAppointmentController> open(FakeClinic clinic) async {
      await startStaff(clinic);
      final c = Get.put(NewAppointmentController());
      await until(() => !c.loading.value);
      return c;
    }

    test('only active services and doctors are offered', () async {
      final clinic = FakeClinic()
        ..on('GET /services', (_) => ok([serviceJson(), serviceJson(id: 's2', name: 'Retired', active: false)]))
        ..on('GET /staff', (_) => ok([staffJson(), staffJson(id: 'd2', name: 'Gone', active: false)]));
      final c = await open(clinic);
      expect(c.services.map((s) => s.id), ['s1']);
      expect(c.staff.map((s) => s.id), ['d1']);
    });

    test('doctors are filtered to the chosen service', () async {
      final clinic = FakeClinic()
        ..on('GET /staff', (_) => ok([staffJson(), staffJson(id: 'd2', name: 'Other', services: const ['s9'])]));
      final c = await open(clinic);
      c.pickService('s1');
      expect(c.eligible.map((s) => s.id), ['d1']);
    });

    test('saving with nothing filled in lists every problem and books nothing', () async {
      final clinic = FakeClinic();
      final c = await open(clinic);
      await c.save();
      expect(c.fieldErrors.keys, containsAll(['service', 'time', 'name', 'consent']));
      expect(clinic.sent('POST /appointments'), isEmpty);
    });

    test('an email that is filled in must be valid; an empty one is fine', () async {
      final c = await open(FakeClinic());
      c.email.text = 'not-an-email';
      await c.save();
      expect(c.fieldErrors.containsKey('email'), isTrue);
      c.email.clear();
      await c.save();
      expect(c.fieldErrors.containsKey('email'), isFalse);
    });

    test('a time taken meanwhile is explained and the times reload', () async {
      final start = DateTime.now().toUtc().add(const Duration(days: 1));
      final clinic = FakeClinic()
        ..on('GET /availability', (_) => ok([{'staff_id': 'd1', 'start_at': start.toIso8601String(), 'end_at': start.add(const Duration(minutes: 30)).toIso8601String()}]))
        ..on('POST /appointments', (_) => apiFail(409, 'slot_unavailable', 'taken'));
      final c = await open(clinic);
      c.pickService('s1');
      await c.pickDay(c.days.first.ymd);
      c.chosen.value = c.slots.value.data!.first;
      c.name.text = 'Priya';
      c.consent.value = true;
      await c.save();
      expect(c.error.value, 'That time was just taken. Pick another time.');
      expect(c.chosen.value, isNull);
      expect(clinic.sent('GET /availability').length, 2);
    });

    test('the booking sends the customer, consent and the doctor of the chosen slot', () async {
      final start = DateTime.now().toUtc().add(const Duration(days: 1));
      final clinic = FakeClinic()
        ..on('GET /availability', (_) => ok([{'staff_id': 'd1', 'start_at': start.toIso8601String(), 'end_at': start.add(const Duration(minutes: 30)).toIso8601String()}]))
        ..on('POST /appointments', (_) => apiFail(422, 'validation_error', 'stop here')); // stop before navigation
      final c = await open(clinic);
      c.pickService('s1');
      await c.pickDay(c.days.first.ymd);
      c.chosen.value = c.slots.value.data!.first;
      c.name.text = ' Priya Shah ';
      c.email.text = 'p@x.test';
      c.consent.value = true;
      await c.save();
      final body = clinic.lastBody('POST /appointments');
      expect(body['service_id'], 's1');
      expect(body['staff_id'], 'd1');
      expect((body['customer'] as Map)['name'], 'Priya Shah');
      expect((body['customer'] as Map)['consent'], true);
      expect((body['customer'] as Map)['phone'], isNull);
    });
  });

  group('services', () {
    test('owners can change services; doctors cannot', () async {
      await startStaff(FakeClinic());
      expect(Get.put(ServicesController()).canEdit, isTrue);
      await startStaff(FakeClinic(role: Role.doctor));
      expect(Get.put(ServicesController()).canEdit, isFalse);
    });

    test('deactivating sends the opposite of the current state', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(ServicesController());
      await until(() => c.items.isNotEmpty);
      await c.toggle(c.items.first);
      expect(clinic.lastBody('PATCH /services/s1'), {'is_active': false});
    });

    test('a server refusal is shown', () async {
      final clinic = FakeClinic()..on('PATCH /services/s1', (_) => apiFail(403, 'forbidden', 'Your role cannot change services.'));
      await startStaff(clinic);
      final c = Get.put(ServicesController());
      await until(() => c.items.isNotEmpty);
      await c.toggle(c.items.first);
      expect(c.error.value, 'Your role cannot change services.');
    });

    group('service form', () {
      Future<ServiceFormController> form(FakeClinic clinic) async {
        await startStaff(clinic);
        return Get.put(ServiceFormController());
      }

      test('starts with sensible defaults for a new service', () async {
        final c = await form(FakeClinic());
        expect(c.duration.text, '30');
        expect(c.lead.text, '60');
        expect(c.cancelWindow.text, '24');
        expect(c.editing, isFalse);
      });

      test('a name is required, duration is at least 5, and numbers must be numbers', () async {
        final clinic = FakeClinic();
        final c = await form(clinic);
        c.duration.text = '3';
        c.bufferBefore.text = 'x';
        c.price.text = '-1';
        await c.save();
        expect(c.fieldError('name'), 'Enter a service name.');
        expect(c.fieldError('duration'), "Duration can't be below 5.");
        expect(c.fieldError('before'), 'Buffer before must be a whole number.');
        expect(c.fieldError('price'), "Price can't be negative.");
        expect(clinic.sent('POST /services'), isEmpty);
      });

      test('editing shows a price the way a person writes it', () {
        expect(ServiceFormController.priceText(0), '0');
        expect(ServiceFormController.priceText(50000), '500');
        expect(ServiceFormController.priceText(50050), '500.50');
        expect(ServiceFormController.priceText(5), '0.05');
      });

      test('a message under a field goes away when the person starts typing in it', () async {
        final c = await form(FakeClinic());
        await c.save();
        expect(c.fieldError('name'), 'Enter a service name.');
        c.price.text = '-1';
        await c.save();
        expect(c.fieldError('price'), isNotNull);
        c.name.text = 'Skin check';
        expect(c.fieldError('name'), isNull); // fixed, so its message is gone
        expect(c.fieldError('price'), isNotNull); // another field's message stays until that one is edited
      });

      test('the price is sent in the smallest unit (500.50 becomes 50050)', () async {
        final clinic = FakeClinic()..on('POST /services', (_) => apiFail(422, 'validation_error', 'stop here'));
        final c = await form(clinic);
        c.name.text = '  Skin check ';
        c.price.text = '500.50';
        await c.save();
        final body = clinic.lastBody('POST /services');
        expect(body['price_minor'], 50050);
        expect(body['name'], 'Skin check');
        expect(body['duration_minutes'], 30);
      });
    });
  });

  group('staff', () {
    test('only roles that may change staff can; others read', () async {
      await startStaff(FakeClinic(role: Role.branchAdmin));
      expect(Get.put(StaffController()).canEdit, isTrue);
      await startStaff(FakeClinic(role: Role.doctor));
      expect(Get.put(StaffController()).canEdit, isFalse);
    });

    test('the list shows title and the services each person offers', () async {
      await startStaff(FakeClinic());
      final c = Get.put(StaffController());
      await until(() => c.items.isNotEmpty && c.services.isNotEmpty);
      expect(c.offered(c.items.first), 'Dermatologist · Consultation');
    });

    test('someone with no services says so', () async {
      final clinic = FakeClinic()..on('GET /staff', (_) => ok([staffJson(services: const [])]));
      await startStaff(clinic);
      final c = Get.put(StaffController());
      await until(() => c.items.isNotEmpty);
      expect(c.offered(c.items.first), contains('No services assigned'));
    });

    test('the staff form clears its name message once a name is typed', () async {
      await startStaff(FakeClinic());
      final c = Get.put(StaffFormController());
      await c.save();
      expect(c.fieldError('name'), 'Enter a name.');
      c.name.text = 'Dr Test';
      expect(c.fieldError('name'), isNull);
    });

    test('adding needs a name', () async {
      final clinic = FakeClinic();
      await startStaff(clinic);
      final c = Get.put(StaffFormController());
      await c.save();
      expect(c.fieldError('name'), 'Enter a name.');
      expect(clinic.sent('POST /staff'), isEmpty);
    });

    group('one staff member', () {
      Future<StaffDetailController> openWith(FakeClinic clinic) async {
        await startStaff(clinic);
        final c = Get.put(StaffDetailController(StaffMember.fromJson(staffJson())));
        await until(() => !c.loading.value);
        return c;
      }

      test('ticking a service sends the full list of ids', () async {
        final clinic = FakeClinic();
        final c = await openWith(clinic);
        final other = Service.fromJson(serviceJson(id: 's2', name: 'Skin Check'));
        await c.toggleService(other, true);
        expect(clinic.lastBody('PATCH /staff/d1'), {'service_ids': ['s1', 's2']});
        expect(c.member.value.serviceIds, ['s1', 's2']);
      });

      test('unticking removes just that service', () async {
        final clinic = FakeClinic();
        final c = await openWith(clinic);
        await c.toggleService(Service.fromJson(serviceJson()), false);
        expect(clinic.lastBody('PATCH /staff/d1'), {'service_ids': <String>[]});
      });

      test('deactivating updates the person', () async {
        final c = await openWith(FakeClinic());
        await c.setActive(false);
        expect(c.member.value.isActive, isFalse);
      });

      test('a refused change is shown and the screen keeps the old value', () async {
        final clinic = FakeClinic()..on('PATCH /staff/d1', (_) => apiFail(403, 'forbidden', 'Not allowed.'));
        final c = await openWith(clinic);
        await c.setActive(false);
        expect(c.error.value, 'Not allowed.');
        expect(c.member.value.isActive, isTrue);
      });

      test('weekly hours: an end before the start is refused and nothing is saved', () async {
        final clinic = FakeClinic();
        final c = await openWith(clinic);
        c.hours.assignAll(const [WeeklyRule(weekday: 0, start: '17:00', end: '09:00')]);
        expect(c.hoursProblem, contains('end after it starts'));
        await c.saveHours();
        expect(clinic.sent('PUT /staff/d1/availability'), isEmpty);
        expect(c.hoursError.value, contains('Monday')); // beside the Save button, not at the top of the page
        expect(c.error.value, isNull);
        c.removeRange(c.hours.first); // fixing the hours clears the message
        expect(c.hoursError.value, isNull);
      });

      test('weekly hours: overlapping ranges on a day are refused, split shifts are fine', () async {
        final c = await openWith(FakeClinic());
        c.hours.assignAll(const [WeeklyRule(weekday: 1, start: '09:00', end: '13:00'), WeeklyRule(weekday: 1, start: '12:00', end: '17:00')]);
        expect(c.hoursProblem, contains('overlap'));
        c.hours.assignAll(const [WeeklyRule(weekday: 1, start: '09:00', end: '13:00'), WeeklyRule(weekday: 1, start: '14:00', end: '18:00')]);
        expect(c.hoursProblem, isNull);
      });

      test('weekly hours are saved as HH:mm:00 and confirmed', () async {
        final clinic = FakeClinic();
        final c = await openWith(clinic);
        c.addRange(0);
        await c.saveHours();
        expect(clinic.lastBody('PUT /staff/d1/availability'), {
          'rules': [{'weekday': 0, 'start_time': '09:00:00', 'end_time': '17:00:00'}],
        });
        expect(c.hoursSaved.value, isTrue);
      });

      test('editing the hours again clears the "Saved" mark', () async {
        final c = await openWith(FakeClinic());
        c.addRange(0);
        await c.saveHours();
        c.addRange(1);
        expect(c.hoursSaved.value, isFalse);
      });
    });
  });
}
