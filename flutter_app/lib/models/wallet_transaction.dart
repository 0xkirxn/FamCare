class WalletTransaction {
  final int id;
  final double amount;
  final String transactionType; // 'credit' or 'debit'
  final String? description;
  final int? referenceId;
  final DateTime createdAt;

  WalletTransaction({
    required this.id,
    required this.amount,
    required this.transactionType,
    this.description,
    this.referenceId,
    required this.createdAt,
  });

  factory WalletTransaction.fromJson(Map<String, dynamic> json) {
    return WalletTransaction(
      id: json['id'],
      amount: double.parse(json['amount'].toString()),
      transactionType: json['transaction_type'],
      description: json['description'],
      referenceId: json['reference_id'],
      createdAt: DateTime.parse(json['created_at']),
    );
  }
}

class WalletBalance {
  final int patientId;
  final double balance;
  final List<WalletTransaction> recentTransactions;

  WalletBalance({
    required this.patientId,
    required this.balance,
    required this.recentTransactions,
  });

  factory WalletBalance.fromJson(Map<String, dynamic> json) {
    return WalletBalance(
      patientId: json['patient_id'],
      balance: double.parse(json['balance'].toString()),
      recentTransactions: (json['recent_transactions'] as List)
          .map((item) => WalletTransaction.fromJson(item))
          .toList(),
    );
  }
}
