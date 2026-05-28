import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:lottie/lottie.dart';
import '../models/checkout_result.dart';
import '../providers/services_provider.dart';
import '../providers/cart_provider.dart';
import '../services/auth_service.dart';
import '../widgets/bottom_nav_layout.dart';
import 'cart_screen.dart';

final checkoutResultProvider = FutureProvider<CheckoutResult>((ref) async {
  final api = ref.read(apiServiceProvider);
  final cart = ref.read(cartProvider);
  // Use authenticated patient if available, otherwise default to guest (patient 1)
  final patientId = AuthService.isAuthenticated ? AuthService.patientId : 1;
  return api.checkout(items: cart, patientId: patientId);
});

class ResultScreen extends ConsumerWidget {
  const ResultScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final resultAsync = ref.watch(checkoutResultProvider);
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Booking Status'),
        automaticallyImplyLeading: false,
        elevation: 0,
      ),
      body: resultAsync.when(
        loading: () => Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const CircularProgressIndicator(),
              const SizedBox(height: 24),
              Text('Processing your booking...', style: theme.textTheme.titleMedium),
            ],
          ),
        ),
        error: (err, _) => _buildError(context, ref, err.toString(), theme),
        data: (result) {
          if (result.success) {
            return _buildSuccess(context, ref, result, theme);
          } else {
            return _buildFailure(context, ref, result, theme);
          }
        },
      ),
    );
  }

  Widget _buildSuccess(BuildContext context, WidgetRef ref, CheckoutResult result, ThemeData theme) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Lottie.network(
              'https://lottie.host/82da9408-db23-4467-86f7-b0800b73b3e2/j4lT212kY6.json', // Sample Success Lottie
              height: 150,
              repeat: false,
              errorBuilder: (context, error, stackTrace) => const Icon(
                Icons.check_circle,
                color: Colors.green,
                size: 100,
              ),
            ),
            const SizedBox(height: 24),
            Text(
              'Booking Confirmed!',
              style: theme.textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.bold,
                color: theme.colorScheme.primary,
              ),
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                color: theme.cardTheme.color,
                borderRadius: BorderRadius.circular(16),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withOpacity(0.05),
                    blurRadius: 16,
                    offset: const Offset(0, 4),
                  )
                ],
              ),
              child: Column(
                children: [
                  Text(
                    '${result.bookingIds!.length} service(s) booked successfully',
                    style: theme.textTheme.titleMedium,
                    textAlign: TextAlign.center,
                  ),
                  const Divider(height: 32),
                  Text(
                    'Booking IDs',
                    style: theme.textTheme.bodySmall,
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    alignment: WrapAlignment.center,
                    children: result.bookingIds!.map((id) => Chip(
                      label: Text('#$id', style: const TextStyle(fontWeight: FontWeight.bold)),
                      backgroundColor: theme.colorScheme.primary.withOpacity(0.1),
                    )).toList(),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 48),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: () {
                  ref.read(cartProvider.notifier).clear();
                  Navigator.pushAndRemoveUntil(
                    context,
                    MaterialPageRoute(builder: (_) => const BottomNavLayout()),
                    (route) => false,
                  );
                },
                child: const Text('Book More Services'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildFailure(BuildContext context, WidgetRef ref, CheckoutResult result, ThemeData theme) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Lottie.network(
              'https://lottie.host/df258287-e21d-400d-83e8-54cc89eeef58/j488xUqA31.json', // Sample Error Lottie
              height: 120,
              repeat: false,
              errorBuilder: (context, error, stackTrace) => Icon(
                Icons.error,
                color: theme.colorScheme.error,
                size: 100,
              ),
            ),
            const SizedBox(height: 24),
            Text(
              'Booking Failed',
              style: theme.textTheme.headlineSmall?.copyWith(
                fontWeight: FontWeight.bold,
                color: theme.colorScheme.error,
              ),
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                color: theme.colorScheme.error.withOpacity(0.05),
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: theme.colorScheme.error.withOpacity(0.3)),
              ),
              child: Column(
                children: [
                  Row(
                    children: [
                      Icon(Icons.info_outline, color: theme.colorScheme.error),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          result.reason ?? 'Unknown error occurred.',
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: theme.colorScheme.error,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (result.failedItem != null) ...[
                    const Divider(height: 32),
                    Text(
                      'Failed Slot Details',
                      style: theme.textTheme.bodySmall,
                    ),
                    const SizedBox(height: 8),
                    Text(
                      '${result.failedItem!.date} at ${result.failedItem!.startTime}',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 48),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: () {
                  ref.invalidate(checkoutResultProvider);
                  Navigator.pushReplacement(
                    context,
                    MaterialPageRoute(builder: (_) => const CartScreen()),
                  );
                },
                child: const Text('Modify Cart'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildError(BuildContext context, WidgetRef ref, String error, ThemeData theme) {
    final isInsufficientFunds = error.contains('Insufficient wallet balance');

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(isInsufficientFunds ? Icons.account_balance_wallet : Icons.warning, color: Colors.orange, size: 80),
            const SizedBox(height: 24),
            Text(
              isInsufficientFunds ? 'Insufficient Funds' : 'Something went wrong',
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 16),
            Text(
              isInsufficientFunds 
                  ? 'Your wallet balance is too low to complete this booking. Please add funds to your wallet and try again.' 
                  : error, 
              textAlign: TextAlign.center, 
              style: theme.textTheme.bodyMedium
            ),
            const SizedBox(height: 32),
            if (isInsufficientFunds)
              ElevatedButton.icon(
                onPressed: () {
                  ref.invalidate(checkoutResultProvider);
                  Navigator.pushAndRemoveUntil(
                    context,
                    MaterialPageRoute(builder: (_) => const BottomNavLayout()),
                    (route) => false,
                  );
                },
                icon: const Icon(Icons.add),
                label: const Text('Add Funds to Wallet'),
                style: ElevatedButton.styleFrom(minimumSize: const Size(double.infinity, 50)),
              )
            else
              OutlinedButton(
                onPressed: () {
                  ref.invalidate(checkoutResultProvider);
                  Navigator.pushReplacement(
                    context,
                    MaterialPageRoute(builder: (_) => const CartScreen()),
                  );
                },
                child: const Text('Go Back'),
                style: OutlinedButton.styleFrom(minimumSize: const Size(double.infinity, 50)),
              ),
          ],
        ),
      ),
    );
  }
}

