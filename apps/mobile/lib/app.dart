import 'package:flutter/material.dart';
import 'package:get/get.dart';

import 'app/core/theme.dart';
import 'app/routes/app_pages.dart';
import 'app/routes/app_routes.dart';
import 'app/services/clinic_service.dart';
import 'app/services/theme_service.dart';
import 'app/widgets/background.dart';
import 'entry/entry.dart';
import 'staff/routes/staff_pages.dart';
import 'staff/routes/staff_routes.dart';
import 'staff/services/auth_service.dart';

/// One app, two sides: patients (`lib/app`) and clinic staff (`lib/staff`). The first screen asks which; after that
/// the app opens straight into the remembered side.
class ReceptionistApp extends StatelessWidget {
  const ReceptionistApp({super.key});

  static String initialRoute() => switch (Get.find<ModeService>().mode) {
        AppMode.patient => Get.find<ClinicService>().hasClinic ? AppRoutes.shell : AppRoutes.clinic,
        AppMode.staff => StaffRoutes.start,
        null => EntryRoutes.welcome,
      };

  @override
  Widget build(BuildContext context) {
    // If the server ends a staff session while someone is using the app, send them to sign in.
    Get.find<AuthService>().onSignedOut = () => Get.offAllNamed<void>(StaffRoutes.login, arguments: {'notice': 'Your session ended. Log in again.'});
    return GetMaterialApp(
      title: 'AI Receptionist',
      debugShowCheckedModeBanner: false,
      initialRoute: initialRoute(),
      getPages: [GetPage(name: EntryRoutes.welcome, page: WelcomeView.new, transition: Transition.fadeIn), ...AppPages.pages, ...StaffPages.pages],
      themeMode: Get.find<ThemeService>().mode.value,
      theme: buildTheme(Tokens.light, Brightness.light),
      darkTheme: buildTheme(Tokens.dark, Brightness.dark),
      defaultTransition: Transition.fadeIn,
      builder: (context, child) => AnimatedBackdrop(child: child ?? const SizedBox.shrink()),
    );
  }
}
