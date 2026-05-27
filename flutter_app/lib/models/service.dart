class Service {
  final int id;
  final String name;
  final int durationMinutes;
  final double price;

  Service({
    required this.id,
    required this.name,
    required this.durationMinutes,
    required this.price,
  });

  factory Service.fromJson(Map<String, dynamic> json) {
    return Service(
      id: json['id'],
      name: json['name'],
      durationMinutes: json['duration_minutes'],
      price: double.parse(json['price'].toString()),
    );
  }
}
