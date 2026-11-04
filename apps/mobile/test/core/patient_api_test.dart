import 'dart:convert';

import 'package:ai_receptionist/app/core/api.dart';
import 'package:ai_receptionist/app/data/providers/patient_api.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support.dart';

PatientApi apiOver(FakeAdapter adapter) {
  final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1', validateStatus: (_) => true))..httpClientAdapter = adapter;
  return PatientApi(ApiClient.withDio(dio), 'glow');
}

void main() {
  test('every call is scoped to the clinic slug', () async {
    final adapter = FakeAdapter((_) => ok(catalogJson()));
    await apiOver(adapter).catalog();
    expect(adapter.requests.single.path, '/public/glow/catalog');
  });

  test('the slug is URL-encoded so it cannot change the path', () async {
    final adapter = FakeAdapter((_) => ok(catalogJson()));
    final dio = Dio(BaseOptions(baseUrl: 'http://test/api/v1', validateStatus: (_) => true))..httpClientAdapter = adapter;
    await PatientApi(ApiClient.withDio(dio), 'a/b?x').catalog();
    expect(adapter.requests.single.path, '/public/a%2Fb%3Fx/catalog');
  });

  test('me() is null when signed out, and an error for anything else', () async {
    expect(await apiOver(FakeAdapter((_) => apiFail(401, 'not_signed_in', 'Sign in'))).me(), isNull);
    await expectLater(apiOver(FakeAdapter((_) => apiFail(500, 'boom', 'Broke'))).me(), throwsA(isA<ApiError>()));
  });

  test('a network failure becomes an ApiError with status 0', () async {
    final adapter = FakeAdapter((_) => ok(null))..offline = true;
    final error = await apiOver(adapter).catalog().then<ApiError?>((_) => null, onError: (Object e) => e as ApiError);
    expect(error?.status, 0);
    expect(error?.code, 'network_error');
  });

  test('availability sends the optional filters only when given', () async {
    final adapter = FakeAdapter((_) => ok(<Object>[]));
    final api = apiOver(adapter);
    await api.availability('s1', '2026-11-04');
    await api.availability('s1', '2026-11-04', staffId: 'd1', movingId: 'a1');
    expect(adapter.requests[0].queryParameters, {'service_id': 's1', 'date': '2026-11-04'});
    expect(adapter.requests[1].queryParameters, {'service_id': 's1', 'date': '2026-11-04', 'staff_id': 'd1', 'exclude_appointment_id': 'a1'});
  });

  test('book sends consent, UTC time, and leaves out empty optional fields', () async {
    final adapter = FakeAdapter((_) => ok(visitJson()));
    await apiOver(adapter).book(serviceId: 's1', startAt: DateTime.utc(2026, 11, 4, 10, 30), name: 'Priya', phone: '');
    final body = adapter.requests.single.data as Map<String, dynamic>;
    expect(body, {'service_id': 's1', 'start_at': '2026-11-04T10:30:00.000Z', 'name': 'Priya', 'consent': true});
    expect(adapter.requests.single.method, 'POST');
    expect(adapter.requests.single.path, '/public/glow/patient/appointments');
  });

  test('chat carries the conversation token only after the first message', () async {
    final adapter = FakeAdapter((_) => ok({'reply': 'Hi', 'conversation_token': 't1', 'status': 'ai'}));
    final api = apiOver(adapter);
    await api.chat('hello');
    final reply = await api.chat('again', token: 't1');
    expect(adapter.requests[0].data, {'message': 'hello'});
    expect(adapter.requests[1].data, {'message': 'again', 'conversation_token': 't1'});
    expect(reply.token, 't1');
  });

  test('history sends the token in the header', () async {
    final adapter = FakeAdapter((_) => ok([
          {'id': '1', 'role': 'customer', 'content': 'hi'},
        ]));
    final rows = await apiOver(adapter).history('t1');
    expect(adapter.requests.single.headers['X-Conversation-Token'], 't1');
    expect(rows.single.content, 'hi');
  });

  test('reschedule posts the new time and doctor', () async {
    final adapter = FakeAdapter((_) => ok(visitJson()));
    await apiOver(adapter).reschedule('a1', DateTime.utc(2026, 11, 5, 4), staffId: 'd1');
    expect(jsonEncode(adapter.requests.single.data), contains('"staff_id":"d1"'));
    expect(adapter.requests.single.path, '/public/glow/patient/appointments/a1/reschedule');
  });
}
