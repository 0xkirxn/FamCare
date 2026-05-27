import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/service.dart';
import '../services/api_service.dart';

final apiServiceProvider = Provider((ref) => ApiService());

final servicesProvider = FutureProvider<List<Service>>((ref) async {
  final api = ref.read(apiServiceProvider);
  return api.getServices();
});
