abstract class StaffRoutes {
  /// The first screen: shown while the app asks the server whether a session already exists.
  static const start = '/start';

  // Account
  static const login = '/login';
  static const register = '/register';
  static const forgotPassword = '/forgot-password';
  static const resetPassword = '/reset-password';
  static const verifyEmail = '/verify-email';
  static const invitation = '/invitation';
  static const chooseClinic = '/choose-clinic';

  // The app
  static const home = '/';
  static const newAppointment = '/appointments/new';
  static const services = '/services';
  static const serviceForm = '/services/form';
  static const staff = '/staff';
  static const staffForm = '/staff/new';
  static const staffDetail = '/staff/detail';
  static const receptionist = '/receptionist';
  static const knowledge = '/knowledge';
  static const conversation = '/conversations/detail';
  static const calls = '/calls';
  static const notifications = '/notifications';
  static const settings = '/settings';
}
