import '../../../app/data/models/catalog_model.dart';
import '../models/auth_models.dart';
import '../models/clinic_models.dart';
import '../models/notification_model.dart';
import '../models/workspace_models.dart';
import 'staff_api.dart';

/// The clinic's own data, typed. Controllers ask this, never the HTTP client, so the screens stay free of URLs.
class ClinicRepository {
  ClinicRepository(this._api);

  final StaffApi _api;

  Future<Organization> organization() async => Organization.fromJson(await _api.object('GET', '/organizations/me'));

  Future<List<Service>> services() async => [for (final j in await _api.list('/services')) Service.fromJson(j)];

  Future<List<StaffMember>> staff() async => [for (final j in await _api.list('/staff')) StaffMember.fromJson(j)];

  /// Appointments starting between [from] and [to].
  Future<List<Appointment>> appointments(DateTime from, DateTime to) async => [
        for (final j in await _api.list('/appointments', query: {'from': from.toUtc().toIso8601String(), 'to': to.toUtc().toIso8601String()})) Appointment.fromJson(j),
      ];

  Future<ReceptionistConfig> receptionist() async => ReceptionistConfig.fromJson(await _api.object('GET', '/receptionist'));

  // ------------------------------------------------------------------------------- notifications

  Future<List<StaffNotification>> notifications() async => [for (final j in (await _api.object('GET', '/notifications', query: {'limit': 50}))['items'] as List) StaffNotification.fromJson(j as Map<String, dynamic>)];

  Future<int> unreadNotifications() async => ((await _api.object('GET', '/notifications/unread-count'))['count'] as int?) ?? 0;

  Future<void> markNotificationRead(String id) async => _api.send('POST', '/notifications/$id/read');

  Future<void> markAllNotificationsRead() async => _api.send('POST', '/notifications/read-all');

  /// Register or forget this phone for push messages.
  Future<void> registerDevice(String token, String platform) async => _api.send('PUT', '/notifications/devices', body: {'token': token, 'platform': platform}, endsSession: false);

  Future<void> removeDevice(String token, String platform) async => _api.send('POST', '/notifications/devices/remove', body: {'token': token, 'platform': platform}, endsSession: false);

  /// How many conversations are waiting for a person (0 when the role cannot read them).
  Future<int> needsAttention() async => ((await _api.object('GET', '/conversations/needs-attention'))['count'] as int?) ?? 0;

  /// True when this staff member has at least one weekly working-hours rule.
  Future<bool> hasHours(String staffId) async {
    final data = await _api.object('GET', '/staff/$staffId/availability');
    return (data['rules'] as List).isNotEmpty;
  }

  /// Free times for a service on a clinic-local date (`yyyy-MM-dd`), optionally for one doctor.
  Future<List<Slot>> availability(String serviceId, String date, {String? staffId}) async => [
        for (final j in await _api.list('/availability', query: {'service_id': serviceId, 'date': date, 'staff_id': ?staffId})) Slot.fromJson(j),
      ];

  Future<Appointment> createAppointment({
    required String serviceId,
    required DateTime startAt,
    required String customerName,
    required bool consent,
    String? staffId,
    String? email,
    String? phone,
    String? notes,
  }) async =>
      Appointment.fromJson(await _api.object('POST', '/appointments', body: {
        'service_id': serviceId,
        'staff_id': ?staffId,
        'start_at': startAt.toUtc().toIso8601String(),
        'customer': {
          'name': customerName,
          'email': (email == null || email.isEmpty) ? null : email,
          'phone': (phone == null || phone.isEmpty) ? null : phone,
          'consent': consent,
        },
        'notes': (notes == null || notes.isEmpty) ? null : notes,
      }));

  Future<void> rescheduleAppointment(String id, DateTime startAt, {String? staffId}) =>
      _api.send('POST', '/appointments/$id/reschedule', body: {'start_at': startAt.toUtc().toIso8601String(), 'staff_id': ?staffId});

  Future<void> cancelAppointment(String id, {String? reason}) => _api.send('POST', '/appointments/$id/cancel', body: {'reason': ?reason});

  // -------------------------------------------------------------------------------- services

  Future<void> createService(Map<String, dynamic> body) => _api.send('POST', '/services', body: body);

  Future<void> updateService(String id, Map<String, dynamic> body) => _api.send('PATCH', '/services/$id', body: body);

  Future<void> deleteService(String id) => _api.send('DELETE', '/services/$id');

  // -------------------------------------------------------------------------------- staff

  Future<List<Specialty>> specialties() async => [for (final j in await _api.list('/masters/specialties')) Specialty.fromJson(j)];

  Future<void> createStaff({required String name, String? title, String? specialtyId}) =>
      _api.send('POST', '/staff', body: {'name': name, 'title': title, 'specialty_id': specialtyId, 'qualification_ids': <String>[]});

  Future<void> updateStaff(String id, Map<String, dynamic> body) => _api.send('PATCH', '/staff/$id', body: body);

  Future<void> deleteStaff(String id) => _api.send('DELETE', '/staff/$id');

  Future<List<WeeklyRule>> weeklyHours(String staffId) async => [
        for (final j in (await _api.object('GET', '/staff/$staffId/availability'))['rules'] as List) WeeklyRule.fromJson(j as Map<String, dynamic>),
      ];

  Future<void> saveWeeklyHours(String staffId, List<WeeklyRule> rules) =>
      _api.send('PUT', '/staff/$staffId/availability', body: {'rules': [for (final r in rules) r.toJson()]});

  Future<List<TimeOff>> timeOff(String staffId) async => [for (final j in await _api.list('/staff/$staffId/exceptions')) TimeOff.fromJson(j)];

  Future<void> addTimeOff(String staffId, DateTime from, DateTime to, String? reason) =>
      _api.send('POST', '/staff/$staffId/exceptions', body: {'starts_at': from.toUtc().toIso8601String(), 'ends_at': to.toUtc().toIso8601String(), 'reason': reason});

  Future<void> deleteTimeOff(String staffId, String id) => _api.send('DELETE', '/staff/$staffId/exceptions/$id');

  // -------------------------------------------------------------------------------- conversations

  /// [status] is `ai`, `human`, `resolved`, or null for all.
  Future<List<ConversationSummary>> conversations({String? status}) async =>
      [for (final j in await _api.list('/conversations', query: {'status_filter': ?status})) ConversationSummary.fromJson(j)];

  Future<ConversationDetail> conversation(String id) async => ConversationDetail.fromJson(await _api.object('GET', '/conversations/$id'));

  Future<void> reply(String id, String content) => _api.send('POST', '/conversations/$id/messages', body: {'content': content});

  Future<void> resolveConversation(String id) => _api.send('POST', '/conversations/$id/resolve');

  Future<void> returnToAssistant(String id) => _api.send('POST', '/conversations/$id/return-to-assistant');

  // -------------------------------------------------------------------------------- calls

  Future<List<VoiceLine>> voiceLines() async => [for (final j in await _api.list('/voice/lines')) VoiceLine.fromJson(j)];

  Future<void> addVoiceLine({required String phone, String? transfer, required String language}) =>
      _api.send('POST', '/voice/lines', body: {'phone_number': phone, 'transfer_number': (transfer == null || transfer.isEmpty) ? null : transfer, 'language': language});

  Future<void> updateVoiceLine(String id, Map<String, dynamic> body) => _api.send('PATCH', '/voice/lines/$id', body: body);

  Future<void> deleteVoiceLine(String id) => _api.send('DELETE', '/voice/lines/$id');

  Future<CallLog> callLog() async => CallLog.fromJson(await _api.object('GET', '/voice/calls'));

  Future<List<ChatMessage>> callTranscript(String id) async => [
        for (final m in (await _api.object('GET', '/voice/calls/$id'))['messages'] as List)
          ChatMessage(id: (m as Map<String, dynamic>)['id'] as String, role: m['role'] as String, content: m['content'] as String, createdAt: DateTime.now()),
      ];

  // -------------------------------------------------------------------------------- knowledge

  Future<List<KnowledgeDoc>> knowledge() async => [for (final j in await _api.list('/knowledge/documents')) KnowledgeDoc.fromJson(j)];

  Future<void> addFaq(String question, String answer) => _api.send('POST', '/knowledge/documents', body: {'kind': 'faq', 'question': question, 'answer': answer});

  Future<void> addText(String title, String content) => _api.send('POST', '/knowledge/documents', body: {'kind': 'text', 'title': title, 'content': content});

  Future<void> updateKnowledge(String id, String content) => _api.send('PATCH', '/knowledge/documents/$id', body: {'content': content});

  Future<void> reindexKnowledge(String id) => _api.send('POST', '/knowledge/documents/$id/reindex');

  Future<void> deleteKnowledge(String id) => _api.send('DELETE', '/knowledge/documents/$id');

  Future<List<SearchHit>> searchKnowledge(String query) async {
    final data = await _api.send('POST', '/knowledge/search', body: {'query': query});
    return [for (final j in data! as List) SearchHit.fromJson(j as Map<String, dynamic>)];
  }

  // -------------------------------------------------------------------------------- receptionist

  Future<void> saveReceptionist(Map<String, dynamic> body) => _api.send('PUT', '/receptionist', body: body);

  Future<void> publishReceptionist() => _api.send('POST', '/receptionist/publish');

  Future<void> pauseReceptionist() => _api.send('POST', '/receptionist/pause');

  // -------------------------------------------------------------------------------- settings

  Future<void> updateOrganization({required String name, required String timezone, String? industry}) =>
      _api.send('PATCH', '/organizations/me', body: {'name': name, 'timezone': timezone, 'industry': (industry == null || industry.isEmpty) ? null : industry});

  Future<List<Member>> members() async => [for (final j in await _api.list('/organizations/me/members')) Member.fromJson(j)];

  Future<void> invite(String email, String role) => _api.send('POST', '/organizations/me/invitations', body: {'email': email, 'role': role});

  Future<void> changeRole(String userId, String role) => _api.send('PUT', '/organizations/me/members/$userId/role', body: {'role': role});

  Future<List<ClinicLocation>> locations() async => [for (final j in await _api.list('/locations')) ClinicLocation.fromJson(j)];

  Future<void> addLocation({required String name, String? address, required String timezone}) =>
      _api.send('POST', '/locations', body: {'name': name, 'address': (address == null || address.isEmpty) ? null : address, 'timezone': timezone});

  Future<void> deleteLocation(String id) => _api.send('DELETE', '/locations/$id');

  /// One turn of the "try your receptionist" chat. Returns the reply and the conversation to continue.
  Future<({String reply, String conversationId})> previewReceptionist(String message, String? conversationId) async {
    final data = await _api.object('POST', '/receptionist/preview', body: {'message': message, 'conversation_id': ?conversationId});
    return (reply: (data['reply'] as String?) ?? '', conversationId: data['conversation_id'] as String);
  }
}
