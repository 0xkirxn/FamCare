import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/checkout_result.dart';
import 'services_provider.dart';
import 'cart_provider.dart';

final checkoutProvider = FutureProvider.family<CheckoutResult, int>((ref, patientId) async {
  final api = ref.read(apiServiceProvider);
  final cart = ref.read(cartProvider);
  return api.checkout(patientId: patientId, items: cart);
});
