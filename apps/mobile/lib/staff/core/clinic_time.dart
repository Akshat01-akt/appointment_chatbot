import 'package:timezone/timezone.dart' as tz;

import '../../app/core/time.dart';

/// Midnight at the start of [year]-[month]-[day] in the clinic's time zone, as an instant.
DateTime startOfClinicDay(String zone, int year, int month, int day) => tz.TZDateTime(locationFor(zone), year, month, day).toUtc();

/// The clinic-local calendar date of [instant].
({int year, int month, int day}) clinicDate(DateTime instant, String zone) {
  final d = inClinic(instant, zone);
  return (year: d.year, month: d.month, day: d.day);
}

bool sameClinicDay(DateTime a, DateTime b, String zone) => clinicDate(a, zone) == clinicDate(b, zone);

/// The clinic-local Monday on or before [instant].
({int year, int month, int day}) clinicWeekStart(DateTime instant, String zone) {
  final d = inClinic(instant, zone);
  final monday = DateTime.utc(d.year, d.month, d.day).subtract(Duration(days: d.weekday - 1));
  return (year: monday.year, month: monday.month, day: monday.day);
}

/// [days] after a clinic-local date (the date arithmetic is done on the calendar, so daylight saving cannot skew it).
({int year, int month, int day}) addClinicDays(({int year, int month, int day}) date, int days) {
  final d = DateTime.utc(date.year, date.month, date.day + days);
  return (year: d.year, month: d.month, day: d.day);
}

DateTime startOf(String zone, ({int year, int month, int day}) date) => startOfClinicDay(zone, date.year, date.month, date.day);
