import 'service.dart';
import 'caregiver.dart';

class CartItem {
  final Service service;
  final Caregiver caregiver;
  final DateTime date;
  final String startTime;

  CartItem({
    required this.service,
    required this.caregiver,
    required this.date,
    required this.startTime,
  });

  Map<String, dynamic> toJson() {
    return {
      'service_id': service.id,
      'caregiver_id': caregiver.id,
      'date': '${date.year}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}',
      'start_time': startTime,
    };
  }

  String get displayTime {
    final parts = startTime.split(':');
    final hour = int.parse(parts[0]);
    final minute = parts[1];
    final period = hour >= 12 ? 'PM' : 'AM';
    final displayHour = hour > 12 ? hour - 12 : (hour == 0 ? 12 : hour);
    return '$displayHour:$minute $period';
  }
}
