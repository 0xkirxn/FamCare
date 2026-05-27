import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/caregiver.dart';
import 'services_provider.dart';

final caregiversProvider = FutureProvider.family<List<Caregiver>, int>((ref, serviceId) async {
  final api = ref.read(apiServiceProvider);
  return api.getCaregivers(serviceId);
});
