import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../services/auth_service.dart';
import 'staff_routes.dart';

/// Where a person belongs right now, given who they are. One rule, used by every guard and after sign-in:
/// signed out -> sign in; no clinic yet -> join one; several clinics and none chosen -> choose; else the app.
String routeFor(AuthService auth) {
  if (!auth.signedIn) return StaffRoutes.login;
  if (auth.hasNoClinic) return StaffRoutes.invitation;
  if (auth.needsClinicChoice) return StaffRoutes.chooseClinic;
  return StaffRoutes.home;
}

/// Screens that need a signed-in person in a clinic. Anyone else is sent where they belong.
class AuthGuard extends GetMiddleware {
  @override
  int? get priority => 1;

  @override
  RouteSettings? redirect(String? route) {
    final target = routeFor(Get.find<AuthService>());
    // Someone who belongs in the app may open any app screen; anyone else is sent to the step they are missing.
    return target == StaffRoutes.home ? null : RouteSettings(name: target);
  }
}

/// Screens for people who are not signed in (login, register, ...). A signed-in person goes on to the app.
class GuestGuard extends GetMiddleware {
  @override
  int? get priority => 1;

  @override
  RouteSettings? redirect(String? route) {
    final auth = Get.find<AuthService>();
    return auth.signedIn ? RouteSettings(name: routeFor(auth)) : null;
  }
}

/// The join and choose-clinic screens: signed in, but not yet in a clinic.
class SignedInGuard extends GetMiddleware {
  @override
  int? get priority => 1;

  @override
  RouteSettings? redirect(String? route) {
    final auth = Get.find<AuthService>();
    return auth.signedIn ? null : const RouteSettings(name: StaffRoutes.login);
  }
}
