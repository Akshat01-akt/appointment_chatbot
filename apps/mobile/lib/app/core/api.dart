import 'dart:io';

import 'package:cookie_jar/cookie_jar.dart';
import 'package:dio/dio.dart';
import 'package:dio_cookie_manager/dio_cookie_manager.dart';
import 'package:path_provider/path_provider.dart';

import 'config.dart';

class ApiError implements Exception {
  ApiError(this.status, this.code, this.message);

  /// 0 means the server could not be reached at all.
  final int status;
  final String code;
  final String message;

  bool get isSignedOut => status == 401;

  @override
  String toString() => message;
}

/// Turns an API error body (`{"error": {"code", "message"}}`) into an [ApiError].
ApiError apiErrorFrom(int status, Object? body) {
  final error = body is Map ? body['error'] : null;
  if (error is Map) {
    return ApiError(
      status,
      (error['code'] as String?) ?? 'unknown_error',
      (error['message'] as String?) ?? 'Something went wrong. Try again.',
    );
  }
  return ApiError(status, 'unknown_error', 'Something went wrong. Try again.');
}

/// One HTTP client for the whole app. It keeps the patient's session cookie on the device,
/// so staying signed in survives a restart. A native app sends no Origin header, which the API accepts.
class ApiClient {
  ApiClient._(this._dio);

  final Dio _dio;

  /// The server this client talks to (the address before `/api/v1`).
  String get origin => _dio.options.baseUrl.replaceFirst(RegExp(r'/api/v1$'), '');

  /// Points the client at another server. The website forwards `/api/v1` to the API, so the website's own
  /// address works as well as the API's.
  void useOrigin(String address) => _dio.options.baseUrl = '${address.replaceFirst(RegExp(r'/+$'), '')}/api/v1';

  /// Sent with every request, for example the staff app's `X-Organization-ID`.
  final Map<String, String> defaultHeaders = {};

  static Future<ApiClient> create() async {
    final dir = await getApplicationSupportDirectory();
    final jar = PersistCookieJar(storage: FileStorage('${dir.path}${Platform.pathSeparator}cookies'));
    final dio = Dio(BaseOptions(
      baseUrl: '$apiBaseUrl/api/v1',
      connectTimeout: const Duration(seconds: 6),
      receiveTimeout: const Duration(seconds: 30),
      validateStatus: (_) => true, // errors are read from the body, not thrown
    ))
      ..interceptors.add(CookieManager(jar));
    return ApiClient._(dio);
  }

  /// For tests: a client over any Dio (for example one with a fake adapter).
  ApiClient.withDio(this._dio);

  Future<Object?> send(
    String method,
    String path, {
    Object? body,
    Map<String, dynamic>? query,
    Map<String, String>? headers,
  }) async {
    final Response<Object?> response;
    try {
      response = await _dio.request<Object?>(
        path,
        data: body,
        queryParameters: query,
        options: Options(method: method, headers: {...defaultHeaders, ...?headers}),
      );
    } on DioException {
      throw ApiError(0, 'network_error', 'Could not reach the server. Check your connection and try again.');
    }
    final status = response.statusCode ?? 0;
    if (status >= 400) throw apiErrorFrom(status, response.data);
    return response.data;
  }
}
