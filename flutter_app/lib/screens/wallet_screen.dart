import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import '../providers/services_provider.dart';
import '../models/wallet_transaction.dart';
import '../services/auth_service.dart';
import 'login_screen.dart';

class WalletScreen extends ConsumerStatefulWidget {
  const WalletScreen({super.key});

  @override
  ConsumerState<WalletScreen> createState() => _WalletScreenState();
}

class _WalletScreenState extends ConsumerState<WalletScreen> {
  late Future<WalletBalance> _walletFuture;

  @override
  void initState() {
    super.initState();
    _loadWallet();
  }

  void _loadWallet() {
    if (!AuthService.isAuthenticated) {
      _walletFuture = Future.error('Please login to access wallet');
      return;
    }
    _walletFuture = ref.read(apiServiceProvider).getWalletBalance();
  }

  void _handleAuthError() {
    AuthService.logout();
    Navigator.pushAndRemoveUntil(
      context,
      MaterialPageRoute(builder: (_) => const LoginScreen()),
      (route) => false,
    );
  }

  void _showTransactionDialog(bool isDeposit) {
    final TextEditingController _amountController = TextEditingController();
    
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(isDeposit ? 'Add Funds' : 'Withdraw Funds'),
        content: TextField(
          controller: _amountController,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          decoration: const InputDecoration(
            labelText: 'Amount (₹)',
            prefixIcon: Icon(Icons.currency_rupee),
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () async {
              final amount = double.tryParse(_amountController.text);
              if (amount == null || amount <= 0) {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Please enter a valid positive amount'), backgroundColor: Colors.red),
                );
                return;
              }
              
              Navigator.pop(context);
              _processTransaction(amount, isDeposit);
            },
            child: Text(isDeposit ? 'Add' : 'Withdraw'),
          ),
        ],
      ),
    );
  }

  Future<void> _processTransaction(double amount, bool isDeposit) async {
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (context) => const Center(child: CircularProgressIndicator()),
    );

    try {
      if (isDeposit) {
        await ref.read(apiServiceProvider).addFunds(amount);
      } else {
        await ref.read(apiServiceProvider).withdrawFunds(amount);
      }
      
      if (!mounted) return;
      Navigator.pop(context); // Close loading dialog
      
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Successfully ${isDeposit ? 'added' : 'withdrew'} ₹${amount.toStringAsFixed(2)}'),
          backgroundColor: Colors.green,
        ),
      );
      
      setState(() {
        _loadWallet();
      });
    } catch (e) {
      if (!mounted) return;
      Navigator.pop(context); // Close loading dialog
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.toString()), backgroundColor: Colors.red),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Wallet'),
        elevation: 0,
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          setState(() {
            _loadWallet();
          });
        },
        child: FutureBuilder<WalletBalance>(
          future: _walletFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const Center(child: CircularProgressIndicator());
            } else if (snapshot.hasError) {
              final errorMsg = snapshot.error.toString();
              if (errorMsg.contains('401') || errorMsg.contains('expired') || errorMsg.contains('login')) {
                WidgetsBinding.instance.addPostFrameCallback((_) => _handleAuthError());
                return const Center(child: CircularProgressIndicator());
              }
              return Center(
                child: Padding(
                  padding: const EdgeInsets.all(16.0),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(Icons.error_outline, size: 64, color: theme.colorScheme.error),
                      const SizedBox(height: 16),
                      Text('Error: $errorMsg', style: TextStyle(color: theme.colorScheme.error)),
                      const SizedBox(height: 24),
                      ElevatedButton(
                        onPressed: () => setState(() => _loadWallet()),
                        child: const Text('Retry'),
                      ),
                    ],
                  ),
                ),
              );
            }

            final walletData = snapshot.data!;
            
            return CustomScrollView(
              slivers: [
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.all(16.0),
                    child: Container(
                      padding: const EdgeInsets.all(24),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [theme.colorScheme.primary, theme.colorScheme.secondary],
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(24),
                        boxShadow: [
                          BoxShadow(
                            color: theme.colorScheme.primary.withOpacity(0.3),
                            blurRadius: 15,
                            offset: const Offset(0, 8),
                          ),
                        ],
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Available Balance',
                            style: TextStyle(color: Colors.white70, fontSize: 16),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            '₹${walletData.balance.toStringAsFixed(2)}',
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 36,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                          const SizedBox(height: 24),
                          Row(
                            children: [
                              Expanded(
                                child: ElevatedButton.icon(
                                  onPressed: () => _showTransactionDialog(true),
                                  icon: const Icon(Icons.add, color: Colors.black87),
                                  label: const Text('Add Funds', style: TextStyle(color: Colors.black87)),
                                  style: ElevatedButton.styleFrom(
                                    backgroundColor: Colors.white,
                                    padding: const EdgeInsets.symmetric(vertical: 12),
                                    shape: RoundedRectangleBorder(
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 16),
                              Expanded(
                                child: OutlinedButton.icon(
                                  onPressed: () => _showTransactionDialog(false),
                                  icon: const Icon(Icons.arrow_upward, color: Colors.white),
                                  label: const Text('Withdraw', style: TextStyle(color: Colors.white)),
                                  style: OutlinedButton.styleFrom(
                                    side: const BorderSide(color: Colors.white70),
                                    padding: const EdgeInsets.symmetric(vertical: 12),
                                    shape: RoundedRectangleBorder(
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                    child: Text(
                      'Recent Transactions',
                      style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.bold),
                    ),
                  ),
                ),
                walletData.recentTransactions.isEmpty
                    ? SliverToBoxAdapter(
                        child: Padding(
                          padding: const EdgeInsets.all(32.0),
                          child: Center(
                            child: Column(
                              children: [
                                Icon(Icons.receipt_long, size: 64, color: Colors.grey.withOpacity(0.5)),
                                const SizedBox(height: 16),
                                const Text('No recent transactions', style: TextStyle(color: Colors.grey)),
                              ],
                            ),
                          ),
                        ),
                      )
                    : SliverList(
                        delegate: SliverChildBuilderDelegate(
                          (context, index) {
                            final tx = walletData.recentTransactions[index];
                            final isCredit = tx.transactionType == 'credit';
                            
                            return Card(
                              margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                              child: ListTile(
                                leading: CircleAvatar(
                                  backgroundColor: isCredit ? Colors.green.withOpacity(0.1) : Colors.red.withOpacity(0.1),
                                  child: Icon(
                                    isCredit ? Icons.arrow_downward : Icons.arrow_upward,
                                    color: isCredit ? Colors.green : Colors.red,
                                  ),
                                ),
                                title: Text(tx.description ?? (isCredit ? 'Credit' : 'Debit')),
                                subtitle: Text(
                                  DateFormat('MMM d, y • h:mm a').format(tx.createdAt.toLocal()),
                                  style: theme.textTheme.bodySmall,
                                ),
                                trailing: Text(
                                  '${isCredit ? '+' : '-'} ₹${tx.amount.toStringAsFixed(2)}',
                                  style: TextStyle(
                                    color: isCredit ? Colors.green : Colors.red,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 16,
                                  ),
                                ),
                              ),
                            );
                          },
                          childCount: walletData.recentTransactions.length,
                        ),
                      ),
              ],
            );
          },
        ),
      ),
    );
  }
}
