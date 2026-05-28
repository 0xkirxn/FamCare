import 'dart:convert';
import 'package:http/http.dart' as http;
import '../config.dart';
import '../models/service.dart';
import '../models/caregiver.dart';
import '../models/slot.dart';
import '../models/wallet_transaction.dart';
import '../models/cart_item.dart';
import '../models/checkout_result.dart';
import 'auth_service.dart';
import 'package:uuid/uuid.dart';

class ApiService {
  final String baseUrl = Config.apiBaseUrl;

  Map<String, String> get _headers {
    final headers = {'Content-Type': 'application/json'};
    if (AuthService.isAuthenticated) {
      headers.addAll(AuthService.authHeaders);
    }
    return headers;
  }

  Future<List<Service>> getServices() async {
    final response = await http.get(
      Uri.parse('$baseUrl/services'),
      headers: _headers,
    );
    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      return data.map((json) => Service.fromJson(json)).toList();
    }
    throw Exception('Failed to load services');
  }

  Future<List<Caregiver>> getCaregivers(int serviceId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/caregivers?service_id=$serviceId'),
      headers: _headers,
    );
    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      return data.map((json) => Caregiver.fromJson(json)).toList();
    }
    throw Exception('Failed to load caregivers');
  }

  Future<List<Slot>> getAvailableSlots({
    required int serviceId,
    required int caregiverId,
    required DateTime date,
  }) async {
    final dateStr = '${date.year}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}';
    final response = await http.get(
      Uri.parse('$baseUrl/slots/available?service_id=$serviceId&caregiver_id=$caregiverId&date=$dateStr'),
      headers: _headers,
    );
    if (response.statusCode == 200) {
      final data = json.decode(response.body);
      final List<dynamic> slots = data['slots'];
      return slots.map((json) => Slot.fromJson(json)).toList();
    }
    throw Exception('Failed to load slots');
  }

  Future<CheckoutResult> checkout({
    required List<CartItem> items,
    int? patientId,
  }) async {
    // Use authenticated patient ID if available, otherwise require patientId
    final effectivePatientId = AuthService.isAuthenticated
        ? AuthService.patientId
        : patientId;

    if (effectivePatientId == null) {
      throw Exception('Patient ID required for checkout');
    }

    final idempotencyKey = const Uuid().v4();
    final headers = Map<String, String>.from(_headers)
      ..['X-Idempotency-Key'] = idempotencyKey;

    final response = await http.post(
      Uri.parse('$baseUrl/cart/checkout'),
      headers: headers,
      body: json.encode({
        'patient_id': effectivePatientId,
        'items': items.map((item) => item.toJson()).toList(),
      }),
    );

    if (response.statusCode == 200) {
      return CheckoutResult.fromSuccessJson(json.decode(response.body));
    } else if (response.statusCode == 409) {
      return CheckoutResult.fromFailureJson(json.decode(response.body));
    }
    throw Exception('Checkout failed: ${response.body}');
  }

  Future<List<Map<String, dynamic>>> getBookingHistory() async {
    if (!AuthService.isAuthenticated) {
      throw Exception('Authentication required');
    }

    final response = await http.get(
      Uri.parse('$baseUrl/bookings/patient/${AuthService.patientId}'),
      headers: _headers,
    );

    if (response.statusCode == 200) {
      final data = json.decode(response.body);
      return List<Map<String, dynamic>>.from(data['bookings']);
    }
    throw Exception('Failed to load booking history');
  }

  Future<String> cancelBooking(int bookingId, {String? reason}) async {
    final response = await http.delete(
      Uri.parse('$baseUrl/bookings/$bookingId'),
      headers: _headers,
      body: reason != null ? json.encode({'reason': reason}) : null,
    );

    if (response.statusCode == 200) {
      final data = json.decode(response.body);
      return data['message'] ?? 'Booking cancelled successfully';
    } else {
      final data = json.decode(response.body);
      throw Exception(data['detail'] ?? 'Failed to cancel booking');
    }
  }

  Future<WalletBalance> getWalletBalance() async {
    if (!AuthService.isAuthenticated) {
      throw Exception('Authentication required');
    }
    
    final response = await http.get(
      Uri.parse('$baseUrl/wallet/'),
      headers: _headers,
    );
    
    if (response.statusCode == 200) {
      return WalletBalance.fromJson(json.decode(response.body));
    }
    throw Exception('Failed to load wallet balance: ${response.statusCode} - ${response.body}');
  }

  Future<void> addFunds(double amount) async {
    final response = await http.post(
      Uri.parse('$baseUrl/wallet/add-funds'),
      headers: _headers,
      body: json.encode({'amount': amount}),
    );
    
    if (response.statusCode != 200) {
      final data = json.decode(response.body);
      throw Exception(data['detail'] ?? 'Failed to add funds');
    }
  }

  Future<void> withdrawFunds(double amount) async {
    final response = await http.post(
      Uri.parse('$baseUrl/wallet/withdraw'),
      headers: _headers,
      body: json.encode({'amount': amount}),
    );
    
    if (response.statusCode != 200) {
      final data = json.decode(response.body);
      throw Exception(data['detail'] ?? 'Failed to withdraw funds');
    }
  }
}
