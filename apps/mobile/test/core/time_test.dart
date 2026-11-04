import 'package:ai_receptionist/app/core/time.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  setUpAll(initTimeZones);

  test('nextDays starts today at the clinic, not on the phone', () {
    // 19:00 UTC on 3 Nov is 00:30 on 4 Nov in Kolkata.
    final days = nextDays('Asia/Kolkata', now: DateTime.utc(2026, 11, 3, 19, 0), count: 3);
    expect(days.map((d) => d.ymd), ['2026-11-04', '2026-11-05', '2026-11-06']);
    expect(days.first.label, 'Wed');
    expect(days.first.weekday, 2); // Monday is 0
  });

  test('formatTime shows the clinic clock in lower case', () {
    expect(formatTime(DateTime.utc(2026, 11, 4, 10, 30), 'Asia/Kolkata'), '4:00 pm');
  });

  test('formatDateTime includes the weekday and date', () {
    expect(formatDateTime(DateTime.utc(2026, 11, 4, 10, 30), 'Asia/Kolkata'), 'Wed, 4 Nov, 4:00 pm');
  });

  test('periodOf splits the day at noon and 5pm clinic time', () {
    expect(periodOf(DateTime.utc(2026, 11, 4, 5, 0), 'Asia/Kolkata'), Period.morning); // 10:30
    expect(periodOf(DateTime.utc(2026, 11, 4, 8, 0), 'Asia/Kolkata'), Period.afternoon); // 13:30
    expect(periodOf(DateTime.utc(2026, 11, 4, 12, 0), 'Asia/Kolkata'), Period.evening); // 17:30
  });

  test('an unknown time zone name falls back instead of crashing', () {
    expect(() => formatTime(DateTime.utc(2026, 11, 4), 'Nowhere/Land'), returnsNormally);
  });

  test('formatPrice says Free for zero and formats rupees otherwise', () {
    expect(formatPrice(0, 'INR'), 'Free');
    expect(formatPrice(50000, 'INR'), contains('500'));
  });

  test('a clinic in UTC is shown in UTC, not silently in another zone', () {
    expect(formatTime(DateTime.utc(2026, 11, 4, 10, 30), 'UTC'), '10:30 am');
    expect(isKnownZone('UTC'), isTrue);
  });

  test('older zone names such as Asia/Calcutta still resolve', () {
    expect(isKnownZone('Asia/Calcutta'), isTrue);
    expect(formatTime(DateTime.utc(2026, 11, 4, 10, 30), 'Asia/Calcutta'), '4:00 pm');
  });

  test('isKnownZone rejects names that are not zones', () {
    expect(isKnownZone('Nowhere/Land'), isFalse);
    expect(isKnownZone(''), isFalse);
  });
}
