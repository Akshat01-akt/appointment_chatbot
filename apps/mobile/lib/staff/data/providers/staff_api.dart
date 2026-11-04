import '../../../app/core/api.dart';

/// Called when the server says the session is over, so the app can send the person to sign in.
typedef SessionEnded = void Function();

/// Every call the staff app makes to the clinic API. One place for the 401 rule: if a request that needs
/// a session comes back "not signed in", the session has ended and the app signs the person out.
class StaffApi {
  StaffApi(this._client);

  final ApiClient _client;
  SessionEnded? _onSessionEnded;

  set onSessionEnded(SessionEnded? callback) => _onSessionEnded = callback;

  /// The clinic every following request acts in (the API checks it against the person's memberships).
  void useOrganization(String? id) {
    if (id == null) {
      _client.defaultHeaders.remove('X-Organization-ID');
    } else {
      _client.defaultHeaders['X-Organization-ID'] = id;
    }
  }

  Future<Object?> send(String method, String path, {Object? body, Map<String, dynamic>? query, bool endsSession = true}) async {
    try {
      return await _client.send(method, path, body: body, query: query);
    } on ApiError catch (e) {
      if (e.isSignedOut && endsSession) _onSessionEnded?.call();
      rethrow;
    }
  }

  Future<Map<String, dynamic>> object(String method, String path, {Object? body, Map<String, dynamic>? query}) async =>
      (await send(method, path, body: body, query: query))! as Map<String, dynamic>;

  Future<List<Map<String, dynamic>>> list(String path, {Map<String, dynamic>? query}) async {
    final data = await send('GET', path, query: query);
    return [for (final item in data! as List) item as Map<String, dynamic>];
  }

  // -------------------------------------------------------------------------------- account

  /// Login and register answer with the user and set the session cookie. A wrong password is a 401 that must
  /// not be treated as an expired session, hence [endsSession] is off.
  Future<void> login(String email, String password) async {
    await send('POST', '/auth/login', body: {'email': email, 'password': password}, endsSession: false);
  }

  Future<void> register({required String email, required String password, required String fullName, String? organizationName, required String timezone}) async {
    await send('POST', '/auth/register',
        body: {
          'email': email,
          'password': password,
          'full_name': fullName,
          'organization_name': ?organizationName,
          'timezone': timezone,
        },
        endsSession: false);
  }

  /// Null when there is no session (an answer, not an error).
  Future<Object?> me() => send('GET', '/auth/me', endsSession: false);

  Future<void> logout() => send('POST', '/auth/logout', endsSession: false);

  Future<void> verifyEmail(String email, String code) => send('POST', '/auth/verify-email', body: {'email': email, 'code': code}, endsSession: false);

  Future<void> resendVerification() => send('POST', '/auth/resend-verification');

  Future<void> forgotPassword(String email) => send('POST', '/auth/forgot-password', body: {'email': email}, endsSession: false);

  Future<void> resetPassword(String email, String code, String newPassword) =>
      send('POST', '/auth/reset-password', body: {'email': email, 'code': code, 'new_password': newPassword}, endsSession: false);

  Future<void> acceptInvitation(String token) => send('POST', '/invitations/accept', body: {'token': token});
}
