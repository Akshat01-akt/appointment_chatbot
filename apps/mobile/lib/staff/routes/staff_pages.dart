import 'package:get/get.dart';

import '../modules/auth/bindings/auth_bindings.dart';
import '../modules/auth/views/choose_clinic_view.dart';
import '../modules/auth/views/forgot_view.dart';
import '../modules/auth/views/invitation_view.dart';
import '../modules/auth/views/login_view.dart';
import '../modules/auth/views/register_view.dart';
import '../modules/auth/views/reset_view.dart';
import '../modules/auth/views/verify_view.dart';
import '../modules/calendar/bindings/calendar_binding.dart';
import '../modules/calendar/views/new_appointment_view.dart';
import '../modules/calls/bindings/calls_binding.dart';
import '../modules/calls/views/calls_view.dart';
import '../modules/inbox/bindings/inbox_binding.dart';
import '../modules/inbox/views/conversation_view.dart';
import '../modules/knowledge/bindings/knowledge_binding.dart';
import '../modules/knowledge/views/knowledge_view.dart';
import '../modules/notifications/bindings/notifications_binding.dart';
import '../modules/notifications/views/notifications_view.dart';
import '../modules/receptionist/bindings/receptionist_binding.dart';
import '../modules/receptionist/views/receptionist_view.dart';
import '../modules/services/bindings/services_binding.dart';
import '../modules/services/views/service_form_view.dart';
import '../modules/services/views/services_view.dart';
import '../modules/settings/bindings/settings_binding.dart';
import '../modules/settings/views/settings_view.dart';
import '../modules/shell/bindings/shell_binding.dart';
import '../modules/shell/views/shell_view.dart';
import '../modules/staff/bindings/staff_binding.dart';
import '../modules/staff/views/staff_detail_view.dart';
import '../modules/staff/views/staff_form_view.dart';
import '../modules/staff/views/staff_view.dart';
import '../modules/start/bindings/start_binding.dart';
import '../modules/start/views/start_view.dart';
import 'guards.dart';
import 'staff_routes.dart';

/// Every screen of the staff app and who may open it.
///
/// - Guest screens (log in, register, forgot password): [GuestGuard], a signed-in person is sent on.
/// - Account steps after sign-in (verify email, join a clinic, choose a clinic): [SignedInGuard].
/// - Everything else: [AuthGuard], which needs a signed-in person who is in a clinic.
abstract class StaffPages {
  static final _auth = [AuthGuard()];
  static final _guest = [GuestGuard()];
  static final _signedIn = [SignedInGuard()];

  static final pages = [
    GetPage(name: StaffRoutes.start, page: StartView.new, binding: StartBinding()),
    GetPage(name: StaffRoutes.login, page: LoginView.new, binding: LoginBinding(), middlewares: _guest),
    GetPage(name: StaffRoutes.register, page: RegisterView.new, binding: RegisterBinding(), middlewares: _guest),
    GetPage(name: StaffRoutes.forgotPassword, page: ForgotView.new, binding: ForgotBinding()),
    GetPage(name: StaffRoutes.resetPassword, page: ResetView.new, binding: ResetBinding()),
    GetPage(name: StaffRoutes.verifyEmail, page: VerifyView.new, binding: VerifyBinding(), middlewares: _signedIn),
    GetPage(name: StaffRoutes.invitation, page: InvitationView.new, binding: InvitationBinding(), middlewares: _signedIn),
    GetPage(name: StaffRoutes.chooseClinic, page: ChooseClinicView.new, binding: ChooseClinicBinding(), middlewares: _signedIn),
    GetPage(name: StaffRoutes.home, page: ShellView.new, binding: ShellBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.newAppointment, page: NewAppointmentView.new, binding: NewAppointmentBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.services, page: ServicesView.new, binding: ServicesBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.serviceForm, page: ServiceFormView.new, binding: ServiceFormBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.staff, page: StaffView.new, binding: StaffBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.staffForm, page: StaffFormView.new, binding: StaffFormBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.staffDetail, page: StaffDetailView.new, binding: StaffDetailBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.receptionist, page: ReceptionistView.new, binding: ReceptionistBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.knowledge, page: KnowledgeView.new, binding: KnowledgeBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.conversation, page: ConversationView.new, binding: ConversationBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.notifications, page: NotificationsView.new, binding: NotificationsBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.calls, page: CallsView.new, binding: CallsBinding(), middlewares: _auth),
    GetPage(name: StaffRoutes.settings, page: SettingsView.new, binding: SettingsBinding(), middlewares: _auth),
  ];
}
