class Service {
  const Service({
    required this.id,
    required this.name,
    required this.description,
    required this.durationMinutes,
    required this.bufferBefore,
    required this.bufferAfter,
    required this.priceMinor,
    required this.currency,
    required this.leadTimeMinutes,
    required this.maxAdvanceDays,
    required this.cancellationWindowHours,
    required this.isActive,
  });

  factory Service.fromJson(Map<String, dynamic> j) => Service(
        id: j['id'] as String,
        name: j['name'] as String,
        description: j['description'] as String?,
        durationMinutes: j['duration_minutes'] as int,
        bufferBefore: j['buffer_before_minutes'] as int? ?? 0,
        bufferAfter: j['buffer_after_minutes'] as int? ?? 0,
        priceMinor: j['price_minor'] as int,
        currency: j['currency'] as String,
        leadTimeMinutes: j['lead_time_minutes'] as int? ?? 0,
        maxAdvanceDays: j['max_advance_days'] as int? ?? 90,
        cancellationWindowHours: j['cancellation_window_hours'] as int? ?? 24,
        isActive: j['is_active'] as bool,
      );

  final String id;
  final String name;
  final String? description;
  final int durationMinutes;
  final int bufferBefore;
  final int bufferAfter;
  final int priceMinor;
  final String currency;
  final int leadTimeMinutes;
  final int maxAdvanceDays;
  final int cancellationWindowHours;
  final bool isActive;
}

class StaffMember {
  const StaffMember({
    required this.id,
    required this.name,
    required this.title,
    required this.email,
    required this.isActive,
    required this.serviceIds,
    required this.specialtyId,
    required this.qualificationIds,
  });

  factory StaffMember.fromJson(Map<String, dynamic> j) => StaffMember(
        id: j['id'] as String,
        name: j['name'] as String,
        title: j['title'] as String?,
        email: j['email'] as String?,
        isActive: j['is_active'] as bool,
        serviceIds: List<String>.from(j['service_ids'] as List? ?? const []),
        specialtyId: j['specialty_id'] as String?,
        qualificationIds: List<String>.from(j['qualification_ids'] as List? ?? const []),
      );

  final String id;
  final String name;
  final String? title;
  final String? email;
  final bool isActive;
  final List<String> serviceIds;
  final String? specialtyId;
  final List<String> qualificationIds;

  String get initials => name.split(RegExp(r'\s+')).where((w) => w.isNotEmpty).take(2).map((w) => w[0].toUpperCase()).join();
}

class Appointment {
  const Appointment({
    required this.id,
    required this.status,
    required this.startAt,
    required this.endAt,
    required this.serviceId,
    required this.serviceName,
    required this.staffId,
    required this.staffName,
    required this.customerName,
    required this.customerEmail,
    required this.notes,
  });

  factory Appointment.fromJson(Map<String, dynamic> j) => Appointment(
        id: j['id'] as String,
        status: j['status'] as String,
        startAt: DateTime.parse(j['start_at'] as String),
        endAt: DateTime.parse(j['end_at'] as String),
        serviceId: j['service_id'] as String,
        serviceName: j['service_name'] as String,
        staffId: j['staff_id'] as String,
        staffName: j['staff_name'] as String,
        customerName: j['customer_name'] as String,
        customerEmail: j['customer_email'] as String?,
        notes: j['notes'] as String?,
      );

  final String id;
  final String status;
  final DateTime startAt;
  final DateTime endAt;
  final String serviceId;
  final String serviceName;
  final String staffId;
  final String staffName;
  final String customerName;
  final String? customerEmail;
  final String? notes;

  bool get isConfirmed => status == 'confirmed';
}

class ReceptionistConfig {
  const ReceptionistConfig({
    required this.name,
    required this.greeting,
    required this.tone,
    required this.language,
    required this.fallbackMessage,
    required this.handoffInstructions,
    required this.status,
  });

  factory ReceptionistConfig.fromJson(Map<String, dynamic> j) => ReceptionistConfig(
        name: j['name'] as String,
        greeting: j['greeting'] as String,
        tone: j['tone'] as String,
        language: j['language'] as String,
        fallbackMessage: j['fallback_message'] as String,
        handoffInstructions: j['handoff_instructions'] as String?,
        status: j['status'] as String,
      );

  final String name;
  final String greeting;
  final String tone;
  final String language;
  final String fallbackMessage;
  final String? handoffInstructions;
  final String status; // draft, published or paused

  bool get isPublished => status == 'published';
}

class WeeklyRule {
  const WeeklyRule({required this.weekday, required this.start, required this.end});

  factory WeeklyRule.fromJson(Map<String, dynamic> j) =>
      WeeklyRule(weekday: j['weekday'] as int, start: _hhmm(j['start_time'] as String), end: _hhmm(j['end_time'] as String));

  final int weekday; // 0 = Monday
  final String start; // HH:mm
  final String end;

  Map<String, dynamic> toJson() => {'weekday': weekday, 'start_time': '$start:00', 'end_time': '$end:00'};

  WeeklyRule copyWith({String? start, String? end}) => WeeklyRule(weekday: weekday, start: start ?? this.start, end: end ?? this.end);

  static String _hhmm(String t) => t.length >= 5 ? t.substring(0, 5) : t;
}

class TimeOff {
  const TimeOff({required this.id, required this.startsAt, required this.endsAt, required this.reason});

  factory TimeOff.fromJson(Map<String, dynamic> j) => TimeOff(
        id: j['id'] as String,
        startsAt: DateTime.parse(j['starts_at'] as String),
        endsAt: DateTime.parse(j['ends_at'] as String),
        reason: j['reason'] as String?,
      );

  final String id;
  final DateTime startsAt;
  final DateTime endsAt;
  final String? reason;
}

class Specialty {
  const Specialty({required this.id, required this.name});

  factory Specialty.fromJson(Map<String, dynamic> j) => Specialty(id: j['id'] as String, name: j['name'] as String);

  final String id;
  final String name;
}
