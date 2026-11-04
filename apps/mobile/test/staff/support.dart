import 'dart:convert';

import 'package:ai_receptionist/app/core/api.dart';
import 'package:ai_receptionist/app/services/server_service.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:ai_receptionist/app/services/theme_service.dart';
import 'package:ai_receptionist/staff/core/permissions.dart';
import 'package:ai_receptionist/staff/data/providers/clinic_repository.dart';
import 'package:ai_receptionist/staff/data/providers/staff_api.dart';
import 'package:ai_receptionist/staff/services/auth_service.dart';
import 'package:dio/dio.dart';
import 'package:get/get.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support.dart';

export '../support.dart';

Map<String, dynamic> userJson({bool verified = true, String name = 'Asha Owner'}) =>
    {'id': 'u1', 'email': 'asha@clinic.test', 'full_name': name, 'email_verified': verified, 'is_platform_admin': false};

Map<String, dynamic> membershipJson(Role role, {String id = 'o1', String name = 'Glow Clinic'}) =>
    {'organization_id': id, 'organization_name': name, 'organization_slug': 'glow', 'role': role.api};

Map<String, dynamic> meJson(Role role, {bool verified = true, List<Map<String, dynamic>>? memberships}) =>
    {'user': userJson(verified: verified), 'memberships': memberships ?? [membershipJson(role)]};

Map<String, dynamic> serviceJson({String id = 's1', String name = 'Consultation', bool active = true}) => {
      'id': id,
      'name': name,
      'description': null,
      'duration_minutes': 30,
      'buffer_before_minutes': 0,
      'buffer_after_minutes': 5,
      'price_minor': 50000,
      'currency': 'INR',
      'lead_time_minutes': 60,
      'max_advance_days': 90,
      'cancellation_window_hours': 24,
      'is_active': active,
    };

Map<String, dynamic> staffJson({String id = 'd1', String name = 'Meera Nair', bool active = true, List<String> services = const ['s1']}) =>
    {'id': id, 'name': name, 'title': 'Dermatologist', 'email': null, 'is_active': active, 'service_ids': services, 'specialty_id': null, 'qualification_ids': <String>[]};

Map<String, dynamic> appointmentJson({String id = 'a1', required DateTime start, String status = 'confirmed', String customer = 'Priya Shah'}) => {
      'id': id,
      'status': status,
      'start_at': start.toUtc().toIso8601String(),
      'end_at': start.toUtc().add(const Duration(minutes: 30)).toIso8601String(),
      'service_id': 's1',
      'service_name': 'Consultation',
      'staff_id': 'd1',
      'staff_name': 'Meera Nair',
      'customer_id': 'c1',
      'customer_name': customer,
      'customer_email': 'p@x.test',
      'notes': null,
    };

/// A fake clinic API: answers by method and path, and remembers every request.
class FakeClinic {
  FakeClinic({this.role = Role.owner, this.signedIn = true, this.verified = true, this.memberships});

  Role role;
  bool signedIn;
  bool verified;
  List<Map<String, dynamic>>? memberships;
  final Map<String, Reply Function(RequestOptions)> routes = {};
  late final FakeAdapter adapter = FakeAdapter(handle);

  /// Register an answer for `METHOD /path` (path as the app sends it, without the /api/v1 prefix).
  void on(String key, Reply Function(RequestOptions r) answer) => routes[key] = answer;

  List<RequestOptions> sent(String key) {
    final parts = key.split(' ');
    return adapter.requests.where((r) => r.method == parts[0] && r.path == parts[1]).toList();
  }

  Reply handle(RequestOptions r) {
    final key = '${r.method} ${r.path}';
    final custom = routes[key];
    if (custom != null) return custom(r);
    switch (key) {
      case 'GET /auth/me':
        return signedIn ? ok(meJson(role, verified: verified, memberships: memberships)) : apiFail(401, 'not_signed_in', 'Log in to continue.');
      case 'GET /organizations/me':
        return ok({'id': 'o1', 'name': 'Glow Clinic', 'slug': 'glow', 'timezone': 'Asia/Kolkata', 'industry': null});
      case 'GET /conversations/needs-attention':
        return ok({'count': 0});
      case 'GET /services':
        return ok([serviceJson()]);
      case 'GET /staff':
        return ok([staffJson()]);
      case 'GET /appointments':
        return ok(<Object>[]);
      case 'GET /receptionist':
        return ok({'name': 'Maya', 'greeting': 'Hi!', 'tone': 'friendly', 'language': 'en', 'fallback_message': 'Let me get a person.', 'handoff_instructions': null, 'status': 'published', 'published_at': null});
      case 'GET /voice/calls':
        return ok({'calls': <Object>[], 'minutes_this_month': 0});
      case 'GET /staff/d1/availability':
        return ok({'rules': <Object>[]});
    }
    if (r.method == 'GET' && r.path.endsWith('/availability')) return ok({'rules': <Object>[]});
    if (r.method == 'GET') return ok(<Object>[]);
    return (status: 204, body: null);
  }

  /// The JSON body the app sent in the last request for [key].
  Map<String, dynamic> lastBody(String key) => jsonDecode(jsonEncode(sent(key).last.data)) as Map<String, dynamic>;
}

/// Starts the staff services over a [FakeClinic], the way `initStaffServices` does.
Future<AuthService> startStaff(FakeClinic clinic, {Map<String, Object> saved = const {}, bool refresh = true}) async {
  Get.testMode = true;
  Get.reset();
  SharedPreferences.setMockInitialValues(saved);
  final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1', validateStatus: (_) => true))..httpClientAdapter = clinic.adapter;
  final client = ApiClient.withDio(dio);
  final store = Get.put(await StorageService.create(), permanent: true);
  Get.put(client, permanent: true);
  Get.put(ThemeService(store), permanent: true);
  Get.put(ServerService(client, store), permanent: true);
  final api = Get.put(StaffApi(client), permanent: true);
  Get.put(ClinicRepository(api), permanent: true);
  final auth = Get.put(AuthService(api, store), permanent: true);
  if (refresh) await auth.refresh();
  return auth;
}
