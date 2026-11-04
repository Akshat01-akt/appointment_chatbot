import 'dart:convert';
import 'dart:typed_data';

import 'package:ai_receptionist/app/core/api.dart';
import 'package:ai_receptionist/app/core/theme.dart';
import 'package:ai_receptionist/app/data/models/catalog_model.dart';
import 'package:ai_receptionist/app/services/clinic_service.dart';
import 'package:ai_receptionist/app/services/server_service.dart';
import 'package:ai_receptionist/app/services/session_service.dart';
import 'package:ai_receptionist/app/services/storage_service.dart';
import 'package:ai_receptionist/app/services/theme_service.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:shared_preferences/shared_preferences.dart';

typedef Reply = ({int status, Object? body});

/// A Dio adapter that answers from a function instead of the network, and remembers what was asked.
class FakeAdapter implements HttpClientAdapter {
  FakeAdapter(this.handler);

  final Reply Function(RequestOptions request) handler;
  final requests = <RequestOptions>[];
  bool offline = false;

  @override
  Future<ResponseBody> fetch(RequestOptions options, Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    requests.add(options);
    if (offline) throw DioException.connectionError(requestOptions: options, reason: 'offline');
    final r = handler(options);
    return ResponseBody.fromString(
      r.body == null ? '' : jsonEncode(r.body),
      r.status,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

Reply ok(Object? body) => (status: 200, body: body);
Reply apiFail(int status, String code, String message) => (status: status, body: {'error': {'code': code, 'message': message}});

Map<String, dynamic> catalogJson() => {
      'clinic': {'name': 'Glow Clinic', 'timezone': 'Asia/Kolkata'},
      'services': [
        {'id': 's1', 'name': 'Skin Consultation', 'description': 'Rashes and acne', 'duration_minutes': 30, 'price_minor': 50000, 'currency': 'INR'},
        {'id': 's2', 'name': 'Dental Check', 'description': null, 'duration_minutes': 20, 'price_minor': 0, 'currency': 'INR'},
      ],
      'doctors': [
        {'id': 'd1', 'name': 'Dr Meera Nair', 'title': 'Dermatologist', 'specialty': 'Dermatology', 'qualifications': ['MD'], 'service_ids': ['s1'], 'working_weekdays': [0, 1, 2, 3, 4, 5, 6]},
      ],
    };

Map<String, dynamic> visitJson({String id = 'a1', String status = 'confirmed', bool canChange = true}) => {
      'id': id,
      'status': status,
      'service_id': 's1',
      'staff_id': 'd1',
      'service_name': 'Skin Consultation',
      'doctor_name': 'Dr Meera Nair',
      'start_at': DateTime.now().toUtc().add(const Duration(days: 2)).toIso8601String(),
      'end_at': DateTime.now().toUtc().add(const Duration(days: 2, minutes: 30)).toIso8601String(),
      'can_change': canChange,
    };

/// Starts the shared services over a fake network and in-memory storage, the same way `main` does.
Future<FakeAdapter> startServices(Reply Function(RequestOptions) handler, {Map<String, Object> saved = const {}}) async {
  Get.testMode = true;
  Get.reset();
  SharedPreferences.setMockInitialValues(saved);
  final adapter = FakeAdapter(handler);
  final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1', validateStatus: (_) => true))..httpClientAdapter = adapter;
  final client = ApiClient.withDio(dio);
  final storage = Get.put(await StorageService.create(), permanent: true);
  Get.put(client, permanent: true);
  Get.put(ThemeService(storage), permanent: true);
  Get.put(ServerService(client, storage), permanent: true);
  final clinic = Get.put(ClinicService(client, storage), permanent: true);
  Get.put(SessionService(clinic), permanent: true);
  return adapter;
}

/// Wraps a screen in the app theme with GetX navigation, so widget tests behave like the real app.
Widget testApp({Widget? home, List<GetPage<dynamic>>? pages, String? initialRoute}) => GetMaterialApp(
      theme: buildTheme(Tokens.light, Brightness.light),
      home: home,
      initialRoute: initialRoute,
      getPages: pages,
    );

/// Choose a clinic without going through the network, as if the patient had already entered the code.
void chooseClinic() {
  final clinic = Get.find<ClinicService>();
  clinic.slug.value = 'glow';
  clinic.catalog.value = Catalog.fromJson(catalogJson());
}

/// Waits (briefly) until [done] is true, for results that arrive after a fake network round trip.
Future<void> until(bool Function() done) async {
  for (var i = 0; i < 100 && !done(); i++) {
    await Future<void>.delayed(const Duration(milliseconds: 5));
  }
}
