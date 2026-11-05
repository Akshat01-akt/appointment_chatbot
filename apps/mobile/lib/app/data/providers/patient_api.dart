import '../../core/api.dart';
import '../models/catalog_model.dart';
import '../models/chat_model.dart';
import '../models/contact_model.dart';
import '../models/patient_model.dart';

/// Every call the patient app makes, scoped to one clinic by its slug. Mirrors the website's patient API.
class PatientApi {
  PatientApi(this._client, String slug) : _base = '/public/${Uri.encodeComponent(slug)}';

  final ApiClient _client;
  final String _base;

  Future<Map<String, dynamic>> _object(String method, String path, {Object? body, Map<String, dynamic>? query, Map<String, String>? headers}) async =>
      (await _client.send(method, path, body: body, query: query, headers: headers))! as Map<String, dynamic>;

  Future<List<Map<String, dynamic>>> _list(String path, {Map<String, dynamic>? query, Map<String, String>? headers}) async {
    final data = await _client.send('GET', path, query: query, headers: headers);
    return [for (final item in data! as List) item as Map<String, dynamic>];
  }

  Future<Catalog> catalog() async => Catalog.fromJson(await _object('GET', '$_base/catalog'));

  Future<ContactInfo> contact() async => ContactInfo.fromJson(await _object('GET', '$_base/contact'));

  Future<String> greeting() async => ((await _object('GET', '$_base/widget-config'))['greeting'] as String?) ?? 'Hi! How can I help you today?';

  Future<List<Slot>> availability(String serviceId, String date, {String? staffId, String? movingId}) async {
    final rows = await _list('$_base/availability', query: {
      'service_id': serviceId,
      'date': date,
      'staff_id': ?staffId,
      'exclude_appointment_id': ?movingId,
    });
    return [for (final r in rows) Slot.fromJson(r)];
  }

  Future<void> requestCode(String email) async {
    await _client.send('POST', '$_base/patient/otp', body: {'email': email});
  }

  Future<PatientMe> verifyCode(String email, String code) async =>
      PatientMe.fromJson(await _object('POST', '$_base/patient/verify', body: {'email': email, 'code': code}));

  /// The signed-in patient, or null when signed out (a 401 is an answer, not an error).
  Future<PatientMe?> me() async {
    try {
      return PatientMe.fromJson(await _object('GET', '$_base/patient/me'));
    } on ApiError catch (e) {
      if (e.isSignedOut) return null;
      rethrow;
    }
  }

  /// Remember this phone so booking changes reach the patient as push messages.
  Future<void> registerDevice(String token, String platform) async {
    await _client.send('PUT', '$_base/patient/device', body: {'token': token, 'platform': platform});
  }

  Future<void> removeDevice(String token, String platform) async {
    await _client.send('POST', '$_base/patient/device/remove', body: {'token': token, 'platform': platform});
  }

  Future<void> logout() async {
    await _client.send('POST', '$_base/patient/logout');
  }

  Future<List<PatientAppointment>> appointments() async {
    final rows = await _list('$_base/patient/appointments');
    return [for (final r in rows) PatientAppointment.fromJson(r)];
  }

  Future<PatientAppointment> book({
    required String serviceId,
    required DateTime startAt,
    required String name,
    String? staffId,
    String? phone,
  }) async =>
      PatientAppointment.fromJson(await _object('POST', '$_base/patient/appointments', body: {
        'service_id': serviceId,
        'start_at': startAt.toUtc().toIso8601String(),
        'name': name,
        'consent': true,
        'staff_id': ?staffId,
        if (phone != null && phone.isNotEmpty) 'phone': phone,
      }));

  Future<PatientAppointment> cancel(String id) async =>
      PatientAppointment.fromJson(await _object('POST', '$_base/patient/appointments/$id/cancel', body: <String, dynamic>{}));

  Future<PatientAppointment> reschedule(String id, DateTime startAt, {String? staffId}) async =>
      PatientAppointment.fromJson(await _object('POST', '$_base/patient/appointments/$id/reschedule', body: {
        'start_at': startAt.toUtc().toIso8601String(),
        'staff_id': ?staffId,
      }));

  Future<ChatReply> chat(String message, {String? token}) async => ChatReply.fromJson(await _object('POST', '$_base/chat', body: {
        'message': message,
        'conversation_token': ?token,
      }));

  Future<List<HistoryMessage>> history(String token) async {
    final rows = await _list('$_base/chat/history', headers: {'X-Conversation-Token': token});
    return [for (final r in rows) HistoryMessage.fromJson(r)];
  }
}
