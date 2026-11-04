class PatientService {
  const PatientService({
    required this.id,
    required this.name,
    required this.description,
    required this.durationMinutes,
    required this.priceMinor,
    required this.currency,
  });

  factory PatientService.fromJson(Map<String, dynamic> j) => PatientService(
        id: j['id'] as String,
        name: j['name'] as String,
        description: j['description'] as String?,
        durationMinutes: j['duration_minutes'] as int,
        priceMinor: j['price_minor'] as int,
        currency: j['currency'] as String,
      );

  final String id;
  final String name;
  final String? description;
  final int durationMinutes;
  final int priceMinor;
  final String currency;
}

class PatientDoctor {
  const PatientDoctor({
    required this.id,
    required this.name,
    required this.title,
    required this.specialty,
    required this.qualifications,
    required this.serviceIds,
    required this.workingWeekdays,
  });

  factory PatientDoctor.fromJson(Map<String, dynamic> j) => PatientDoctor(
        id: j['id'] as String,
        name: j['name'] as String,
        title: j['title'] as String?,
        specialty: j['specialty'] as String?,
        qualifications: List<String>.from(j['qualifications'] as List),
        serviceIds: List<String>.from(j['service_ids'] as List),
        workingWeekdays: List<int>.from(j['working_weekdays'] as List), // 0 = Monday
      );

  final String id;
  final String name;
  final String? title;
  final String? specialty;
  final List<String> qualifications;
  final List<String> serviceIds;
  final List<int> workingWeekdays;

  String get subtitle => [specialty ?? title, ...qualifications].whereType<String>().where((s) => s.isNotEmpty).join(' · ');
}

class Catalog {
  const Catalog({required this.clinicName, required this.timezone, required this.services, required this.doctors});

  factory Catalog.fromJson(Map<String, dynamic> j) {
    final clinic = j['clinic'] as Map<String, dynamic>;
    return Catalog(
      clinicName: clinic['name'] as String,
      timezone: clinic['timezone'] as String,
      services: [for (final s in j['services'] as List) PatientService.fromJson(s as Map<String, dynamic>)],
      doctors: [for (final d in j['doctors'] as List) PatientDoctor.fromJson(d as Map<String, dynamic>)],
    );
  }

  final String clinicName;
  final String timezone;
  final List<PatientService> services;
  final List<PatientDoctor> doctors;

  List<PatientDoctor> doctorsFor(String serviceId) => doctors.where((d) => d.serviceIds.contains(serviceId)).toList();
}

class Slot {
  const Slot({required this.staffId, required this.startAt});

  factory Slot.fromJson(Map<String, dynamic> j) =>
      Slot(staffId: j['staff_id'] as String, startAt: DateTime.parse(j['start_at'] as String));

  final String staffId;
  final DateTime startAt;
}
