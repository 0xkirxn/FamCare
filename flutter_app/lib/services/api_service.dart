import 'dart:convert';
import 'package:http/http.dart' as http;
import '../config.dart';
import '../models/service.dart';
import '../models/caregiver.dart';
import '../models/slot.dart';
import '../models/cart_item.dart';
import '../models/checkout_result.dart';

class ApiService {
  final String baseUrl = Config.apiBaseUrl;

  Future<List<Service>> getServices() async {
    final response = await http.get(Uri.parse('$baseUrl/services'));
    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      return data.map((json) => Service.fromJson(json)).toList();
    }
    throw Exception('Failed to load services');
  }

  Future<List<Caregiver>> getCaregivers(int serviceId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/caregivers?service_id=$serviceId'),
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
    );
    if (response.statusCode == 200) {
      final data = json.decode(response.body);
      final List<dynamic> slots = data['slots'];
      return slots.map((json) => Slot.fromJson(json)).toList();
    }
    throw Exception('Failed to load slots');
  }

  Future<CheckoutResult> checkout({
    required int patientId,
    required List<CartItem> items,
  }) async {
    final response = await http.post(
      Uri.parse('$baseUrl/cart/checkout'),
      headers: {'Content-Type': 'application/json'},
      body: json.encode({
        'patient_id': patientId,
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
}
