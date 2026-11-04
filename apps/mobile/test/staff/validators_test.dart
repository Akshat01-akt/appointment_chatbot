import 'package:ai_receptionist/app/core/api.dart';
import 'package:ai_receptionist/app/core/time.dart';
import 'package:ai_receptionist/staff/core/clinic_time.dart';
import 'package:ai_receptionist/staff/core/validators.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  setUpAll(initTimeZones);

  test('email: accepts ordinary addresses and rejects the rest', () {
    expect(validateEmail('asha@clinic.test'), isNull);
    expect(validateEmail('  asha@clinic.test '), isNull);
    for (final bad in ['', 'asha', 'asha@', '@clinic.test', 'a b@c.test', 'a@b']) {
      expect(validateEmail(bad), isNotNull, reason: bad);
    }
  });

  test('password: at least 12 characters, counted exactly', () {
    expect(validatePassword('x' * 11), isNotNull);
    expect(validatePassword('x' * 12), isNull);
    expect(validatePassword(''), isNotNull);
  });

  test('code: exactly six digits', () {
    expect(validateCode('123456'), isNull);
    expect(validateCode(' 123456 '), isNull);
    for (final bad in ['12345', '1234567', 'abcdef', '12 456', '']) {
      expect(validateCode(bad), isNotNull, reason: bad);
    }
  });

  test('time zone: known names only', () {
    expect(isKnownTimeZone('Asia/Kolkata'), isTrue);
    expect(isKnownTimeZone('Europe/London'), isTrue);
    expect(isKnownTimeZone('Nowhere/Land'), isFalse);
    expect(isKnownTimeZone(''), isFalse);
    expect(isKnownTimeZone('IST'), isFalse);
    expect(isKnownTimeZone('UTC'), isTrue);
    expect(isKnownTimeZone('Asia/Calcutta'), isTrue);
  });

  group('invitation links', () {
    const token = 'abcDEF1234567890_-xyz';

    test('a bare token works', () => expect(parseInvitationToken(token), token));

    test('a pasted link works, with other query parts around it', () {
      expect(parseInvitationToken('https://app.example.com/accept-invitation?token=$token'), token);
      expect(parseInvitationToken('https://app.example.com/accept-invitation?x=1&token=$token&y=2'), token);
      expect(parseInvitationToken('  https://app.example.com/accept-invitation?token=$token  '), token);
    });

    test('too short or empty or junk is rejected', () {
      expect(parseInvitationToken(''), isNull);
      expect(parseInvitationToken('abc'), isNull);
      expect(parseInvitationToken('has spaces in it, definitely not a token'), isNull);
      expect(parseInvitationToken('https://app.example.com/accept-invitation'), isNull);
    });
  });

  test('describeError shows API messages and hides anything else', () {
    expect(describeError(ApiError(401, 'invalid_credentials', 'Wrong email or password.')), 'Wrong email or password.');
    expect(describeError(StateError('internal detail')), 'Something went wrong. Try again.');
  });

  group('clinic time', () {
    test('the week starts on the clinic-local Monday', () {
      // 20:00 UTC on Sunday 8 Nov is already Monday 9 Nov 01:30 in Kolkata.
      expect(clinicWeekStart(DateTime.utc(2026, 11, 8, 20), 'Asia/Kolkata'), (year: 2026, month: 9 + 2, day: 9));
      // Wednesday 4 Nov belongs to the week of Monday 2 Nov.
      expect(clinicWeekStart(DateTime.utc(2026, 11, 4, 10), 'Asia/Kolkata'), (year: 2026, month: 11, day: 2));
    });

    test('adding days crosses month ends on the calendar', () {
      expect(addClinicDays((year: 2026, month: 11, day: 29), 3), (year: 2026, month: 12, day: 2));
    });

    test('start of a clinic day is midnight in the clinic, as an instant', () {
      expect(startOfClinicDay('Asia/Kolkata', 2026, 11, 4), DateTime.utc(2026, 11, 3, 18, 30));
    });

    test('two instants are the same day only at the clinic', () {
      final late = DateTime.utc(2026, 11, 3, 19); // 00:30 on 4 Nov in Kolkata
      final early = DateTime.utc(2026, 11, 4, 2); // 07:30 on 4 Nov in Kolkata
      expect(sameClinicDay(late, early, 'Asia/Kolkata'), isTrue);
      expect(sameClinicDay(late, early, 'UTC'), isFalse);
    });
  });
}
