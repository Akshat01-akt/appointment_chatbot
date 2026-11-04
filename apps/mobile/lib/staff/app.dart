import 'package:flutter/material.dart';
import 'package:get/get.dart';

import '../app/core/theme.dart';
import '../app/services/theme_service.dart';
import '../app/widgets/background.dart';
import 'routes/staff_pages.dart';
import 'routes/staff_routes.dart';
import 'services/auth_service.dart';

class StaffApp extends StatelessWidget {
  const StaffApp({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = Get.find<AuthService>();
    // If the server ends the session while someone is using the app, send them to sign in.
    auth.onSignedOut = () => Get.offAllNamed<void>(StaffRoutes.login, arguments: {'notice': 'Your session ended. Log in again.'});
    return GetMaterialApp(
      title: 'Clinic',
      debugShowCheckedModeBanner: false,
      initialRoute: StaffRoutes.start,
      getPages: StaffPages.pages,
      themeMode: Get.find<ThemeService>().mode.value,
      theme: buildTheme(Tokens.light, Brightness.light),
      darkTheme: buildTheme(Tokens.dark, Brightness.dark),
      defaultTransition: Transition.fadeIn,
      builder: (context, child) => AnimatedBackdrop(child: child ?? const SizedBox.shrink()),
    );
  }
}
