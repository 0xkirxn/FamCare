import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'theme/app_theme.dart';
import 'screens/login_screen.dart';

import 'services/auth_service.dart';
import 'widgets/bottom_nav_layout.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await AuthService.init();
  runApp(const ProviderScope(child: FamCareApp()));
}

class FamCareApp extends StatelessWidget {
  const FamCareApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'FamCare',
      theme: AppTheme.lightTheme,
      darkTheme: AppTheme.darkTheme,
      themeMode: ThemeMode.system,
      home: AuthService.isAuthenticated ? const BottomNavLayout() : const LoginScreen(),
      debugShowCheckedModeBanner: false,
    );
  }
}
