import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import '../config.dart';

class AuthService {
  static String? _token;
  static int? _patientId;
  static String? _patientName;

  static String? get token => _token;
  static int? get patientId => _patientId;
  static String? get patientName => _patientName;
  static bool get isAuthenticated => _token != null;

  static Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString('auth_token');
    _patientId = prefs.getInt('auth_patient_id');
    _patientName = prefs.getString('auth_patient_name');
  }

  static Future<Map<String, dynamic>> register({
    required String name,
    required String phone,
    required String password,
    String? email,
  }) async {
    final response = await http.post(
      Uri.parse('${Config.apiBaseUrl}/auth/register'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'name': name,
        'phone': phone,
        'password': password,
        if (email != null) 'email': email,
      }),
    );

    if (response.statusCode == 200) {
      final data = jsonDecode(response.body);
      _token = data['access_token'];
      _patientId = data['patient_id'];
      _patientName = data['patient_name'];
      
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('auth_token', _token!);
      await prefs.setInt('auth_patient_id', _patientId!);
      await prefs.setString('auth_patient_name', _patientName!);
      
      return {'success': true, 'data': data};
    } else {
      final error = jsonDecode(response.body);
      return {'success': false, 'error': error['detail'] ?? 'Registration failed'};
    }
  }

  static Future<Map<String, dynamic>> login({
    required String phone,
    required String password,
  }) async {
    final response = await http.post(
      Uri.parse('${Config.apiBaseUrl}/auth/login'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'phone': phone,
        'password': password,
      }),
    );

    if (response.statusCode == 200) {
      final data = jsonDecode(response.body);
      _token = data['access_token'];
      _patientId = data['patient_id'];
      _patientName = data['patient_name'];
      
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString('auth_token', _token!);
      await prefs.setInt('auth_patient_id', _patientId!);
      await prefs.setString('auth_patient_name', _patientName!);
      
      return {'success': true, 'data': data};
    } else {
      final error = jsonDecode(response.body);
      return {'success': false, 'error': error['detail'] ?? 'Login failed'};
    }
  }

  static Future<void> logout() async {
    _token = null;
    _patientId = null;
    _patientName = null;
    
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('auth_token');
    await prefs.remove('auth_patient_id');
    await prefs.remove('auth_patient_name');
  }

  static Map<String, String> get authHeaders {
    if (_token == null) return {};
    return {'Authorization': 'Bearer $_token'};
  }
}
