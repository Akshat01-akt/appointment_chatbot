class PatientMe {
  const PatientMe({required this.email, required this.name});

  factory PatientMe.fromJson(Map<String, dynamic> j) => PatientMe(email: j['email'] as String, name: j['name'] as String?);

  final String email;
  final String? name;
}

class PatientAppointment {
  const PatientAppointment({
    required this.id,
    required this.status,
    required this.serviceId,
    required this.staffId,
    required this.serviceName,
    required this.doctorName,
    required this.startAt,
    required this.endAt,
    required this.canChange,
  });

  factory PatientAppointment.fromJson(Map<String, dynamic> j) => PatientAppointment(
        id: j['id'] as String,
        status: j['status'] as String,
        serviceId: j['service_id'] as String,
        staffId: j['staff_id'] as String,
        serviceName: j['service_name'] as String,
        doctorName: j['doctor_name'] as String,
        startAt: DateTime.parse(j['start_at'] as String),
        endAt: DateTime.parse(j['end_at'] as String),
        canChange: j['can_change'] as bool,
      );

  final String id;
  final String status;
  final String serviceId;
  final String staffId;
  final String serviceName;
  final String doctorName;
  final DateTime startAt;
  final DateTime endAt;
  final bool canChange;

  bool get isConfirmed => status == 'confirmed';
}
