import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/slot.dart';
import 'services_provider.dart';

class SlotParams {
  final int serviceId;
  final int caregiverId;
  final DateTime date;

  SlotParams({
    required this.serviceId,
    required this.caregiverId,
    required this.date,
  });

  @override
  bool operator ==(Object other) =>
      other is SlotParams &&
      other.serviceId == serviceId &&
      other.caregiverId == caregiverId &&
      other.date == date;

  @override
  int get hashCode => Object.hash(serviceId, caregiverId, date);
}

final slotsProvider = FutureProvider.family<List<Slot>, SlotParams>((ref, params) async {
  final api = ref.read(apiServiceProvider);
  return api.getAvailableSlots(
    serviceId: params.serviceId,
    caregiverId: params.caregiverId,
    date: params.date,
  );
});
