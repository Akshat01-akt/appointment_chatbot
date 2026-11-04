import 'package:ai_receptionist/app/core/api.dart';
import 'package:ai_receptionist/app/data/models/catalog_model.dart';
import 'package:ai_receptionist/app/data/models/chat_model.dart';
import 'package:ai_receptionist/app/data/models/contact_model.dart';
import 'package:ai_receptionist/app/data/models/patient_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support.dart';

void main() {
  test('Catalog parses services, doctors and the clinic time zone', () {
    final c = Catalog.fromJson(catalogJson());
    expect(c.clinicName, 'Glow Clinic');
    expect(c.timezone, 'Asia/Kolkata');
    expect(c.services.map((s) => s.name), ['Skin Consultation', 'Dental Check']);
    expect(c.services.first.priceMinor, 50000);
    expect(c.services.last.description, isNull);
    expect(c.doctors.single.workingWeekdays, hasLength(7));
    expect(c.doctors.single.subtitle, 'Dermatology · MD');
  });

  test('doctorsFor returns only doctors who offer the service', () {
    final c = Catalog.fromJson(catalogJson());
    expect(c.doctorsFor('s1').map((d) => d.id), ['d1']);
    expect(c.doctorsFor('s2'), isEmpty);
  });

  test('PatientAppointment parses and knows when it is confirmed', () {
    final a = PatientAppointment.fromJson(visitJson());
    expect(a.isConfirmed, isTrue);
    expect(a.canChange, isTrue);
    expect(PatientAppointment.fromJson(visitJson(status: 'cancelled')).isConfirmed, isFalse);
  });

  test('ContactInfo joins opening spans', () {
    final c = ContactInfo.fromJson({
      'name': 'Glow',
      'phone': '+91 80',
      'email': null,
      'address': null,
      'hours': [
        {
          'weekday': 0,
          'spans': [
            {'start': '09:00', 'end': '13:00'},
            {'start': '14:00', 'end': '18:00'},
          ],
        },
      ],
    });
    expect(c.hours.single.spans, ['09:00 – 13:00', '14:00 – 18:00']);
    expect(c.email, isNull);
  });

  test('chat history maps roles to who spoke', () {
    expect(const HistoryMessage(id: '1', role: 'customer', content: 'hi').toLine().from, 'me');
    expect(const HistoryMessage(id: '2', role: 'staff', content: 'hi').toLine().from, 'team');
    expect(const HistoryMessage(id: '3', role: 'assistant', content: 'hi').toLine().from, 'maya');
  });

  test('chat status falls back to the receptionist', () {
    expect(chatStatusFrom('human'), ChatStatus.human);
    expect(chatStatusFrom('resolved'), ChatStatus.resolved);
    expect(chatStatusFrom('anything'), ChatStatus.ai);
  });

  group('apiErrorFrom', () {
    test('reads code and message from the API error body', () {
      final e = apiErrorFrom(409, {'error': {'code': 'slot_unavailable', 'message': 'Taken'}});
      expect((e.status, e.code, e.message), (409, 'slot_unavailable', 'Taken'));
    });

    test('falls back to a plain message when the body is not an API error', () {
      final e = apiErrorFrom(500, '<html>');
      expect(e.code, 'unknown_error');
      expect(e.message, 'Something went wrong. Try again.');
    });

    test('a 401 means signed out', () {
      expect(apiErrorFrom(401, null).isSignedOut, isTrue);
      expect(apiErrorFrom(403, null).isSignedOut, isFalse);
    });
  });
}
