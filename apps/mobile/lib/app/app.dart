import 'package:flutter/material.dart';
import 'package:get/get.dart';

import 'core/theme.dart';
import 'routes/app_pages.dart';
import 'routes/app_routes.dart';
import 'services/clinic_service.dart';
import 'services/theme_service.dart';
import 'widgets/background.dart';

class PatientApp extends StatelessWidget {
  const PatientApp({super.key});

  @override
  Widget build(BuildContext context) {
    return GetMaterialApp(
      title: 'Book a visit',
      debugShowCheckedModeBanner: false,
      initialRoute: Get.find<ClinicService>().hasClinic ? AppRoutes.shell : AppRoutes.clinic,
      getPages: AppPages.pages,
      themeMode: Get.find<ThemeService>().mode.value,
      theme: buildTheme(Tokens.light, Brightness.light),
      darkTheme: buildTheme(Tokens.dark, Brightness.dark),
      defaultTransition: Transition.fadeIn,
      builder: (context, child) => AnimatedBackdrop(child: child ?? const SizedBox.shrink()),
    );
  }
}
