import 'package:intl/intl.dart';
import 'package:timezone/data/latest_all.dart' as tzdata; // the full list, so 'UTC' and older names like Asia/Calcutta resolve
import 'package:timezone/timezone.dart' as tz;

bool _ready = false;

/// Loads the time zone database once. Call before any clinic-time helper.
void initTimeZones() {
  if (_ready) return;
  tzdata.initializeTimeZones();
  _ready = true;
}

/// True when [name] is a time zone the database knows (for example Asia/Kolkata, UTC, Asia/Calcutta).
bool isKnownZone(String name) {
  initTimeZones();
  try {
    tz.getLocation(name);
    return true;
  } catch (_) {
    return false;
  }
}

tz.Location locationFor(String name) {
  initTimeZones();
  try {
    return tz.getLocation(name);
  } catch (_) {
    return tz.getLocation('Asia/Kolkata');
  }
}

tz.TZDateTime inClinic(DateTime instant, String zone) => tz.TZDateTime.from(instant.toUtc(), locationFor(zone));

class Day {
  const Day({required this.ymd, required this.weekday, required this.label, required this.dayOfMonth, required this.month});

  final String ymd; // YYYY-MM-DD at the clinic
  final int weekday; // 0 = Monday
  final String label;
  final int dayOfMonth;
  final String month;
}

const weekdayShort = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _monthShort = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// The next [count] calendar days at the clinic, starting today (in the clinic's time zone).
List<Day> nextDays(String zone, {int count = 14, DateTime? now}) {
  final today = inClinic(now ?? DateTime.now(), zone);
  return List.generate(count, (i) {
    final d = DateTime.utc(today.year, today.month, today.day + i);
    final weekday = d.weekday - 1;
    return Day(
      ymd: DateFormat('yyyy-MM-dd').format(d),
      weekday: weekday,
      label: weekdayShort[weekday],
      dayOfMonth: d.day,
      month: _monthShort[d.month - 1],
    );
  });
}

enum Period { morning, afternoon, evening }

Period periodOf(DateTime instant, String zone) {
  final hour = inClinic(instant, zone).hour;
  return hour < 12 ? Period.morning : (hour < 17 ? Period.afternoon : Period.evening);
}

String periodLabel(Period p) => switch (p) {
      Period.morning => 'Morning',
      Period.afternoon => 'Afternoon',
      Period.evening => 'Evening',
    };

String formatTime(DateTime instant, String zone) => DateFormat('h:mm a').format(inClinic(instant, zone)).toLowerCase();

String formatDateTime(DateTime instant, String zone) => '${DateFormat('EEE, d MMM').format(inClinic(instant, zone))}, ${formatTime(instant, zone)}';

String formatPrice(int minor, String currency) {
  if (minor == 0) return 'Free';
  return NumberFormat.simpleCurrency(name: currency, locale: 'en_IN').format(minor / 100);
}
