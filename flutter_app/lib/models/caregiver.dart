class Caregiver {
  final int id;
  final String name;

  Caregiver({required this.id, required this.name});

  factory Caregiver.fromJson(Map<String, dynamic> json) {
    return Caregiver(
      id: json['id'],
      name: json['name'],
    );
  }
}
