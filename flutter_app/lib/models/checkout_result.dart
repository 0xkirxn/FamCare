class CheckoutResult {
  final bool success;
  final List<int>? bookingIds;
  final FailedItem? failedItem;
  final String? reason;

  CheckoutResult({
    required this.success,
    this.bookingIds,
    this.failedItem,
    this.reason,
  });

  factory CheckoutResult.fromSuccessJson(Map<String, dynamic> json) {
    return CheckoutResult(
      success: true,
      bookingIds: List<int>.from(json['booking_ids']),
    );
  }

  factory CheckoutResult.fromFailureJson(Map<String, dynamic> json) {
    final detail = json['detail'];
    return CheckoutResult(
      success: false,
      failedItem: FailedItem.fromJson(detail['failed_item']),
      reason: detail['reason'],
    );
  }
}

class FailedItem {
  final int serviceId;
  final int caregiverId;
  final String date;
  final String startTime;

  FailedItem({
    required this.serviceId,
    required this.caregiverId,
    required this.date,
    required this.startTime,
  });

  factory FailedItem.fromJson(Map<String, dynamic> json) {
    return FailedItem(
      serviceId: json['service_id'],
      caregiverId: json['caregiver_id'],
      date: json['date'],
      startTime: json['start_time'],
    );
  }
}
