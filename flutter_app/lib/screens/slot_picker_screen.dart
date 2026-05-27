import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import '../models/service.dart';
import '../models/caregiver.dart';
import '../models/cart_item.dart';
import '../providers/caregivers_provider.dart';
import '../providers/slots_provider.dart';
import '../providers/cart_provider.dart';
import '../widgets/slot_grid.dart';

class SlotPickerScreen extends ConsumerStatefulWidget {
  final Service service;

  const SlotPickerScreen({super.key, required this.service});

  @override
  ConsumerState<SlotPickerScreen> createState() => _SlotPickerScreenState();
}

class _SlotPickerScreenState extends ConsumerState<SlotPickerScreen> {
  DateTime selectedDate = DateTime.now().add(const Duration(days: 1));
  Caregiver? selectedCaregiver;
  String? selectedSlot;

  List<DateTime> get _next7Days {
    final today = DateTime.now();
    return List.generate(7, (i) => today.add(Duration(days: i + 1)));
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final caregiversAsync = ref.watch(caregiversProvider(widget.service.id));

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.service.name),
        elevation: 0,
      ),
      body: Column(
        children: [
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(vertical: 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16.0),
                    child: Text('Select Date', style: theme.textTheme.titleLarge),
                  ),
                  const SizedBox(height: 12),
                  SizedBox(
                    height: 80,
                    child: ListView.builder(
                      scrollDirection: Axis.horizontal,
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      itemCount: _next7Days.length,
                      itemBuilder: (context, index) {
                        final date = _next7Days[index];
                        final isSelected = date.day == selectedDate.day && date.month == selectedDate.month;
                        
                        return GestureDetector(
                          onTap: () {
                            setState(() {
                              selectedDate = date;
                              selectedSlot = null;
                            });
                          },
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 200),
                            width: 65,
                            margin: const EdgeInsets.only(right: 12),
                            decoration: BoxDecoration(
                              color: isSelected ? theme.colorScheme.primary : theme.cardTheme.color,
                              borderRadius: BorderRadius.circular(16),
                              border: Border.all(
                                color: isSelected ? theme.colorScheme.primary : Colors.grey[300]!,
                              ),
                              boxShadow: isSelected ? [
                                BoxShadow(
                                  color: theme.colorScheme.primary.withOpacity(0.3),
                                  blurRadius: 8,
                                  offset: const Offset(0, 4),
                                )
                              ] : [],
                            ),
                            child: Column(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Text(
                                  DateFormat('EEE').format(date),
                                  style: TextStyle(
                                    color: isSelected ? Colors.white : theme.colorScheme.onSurface.withOpacity(0.6),
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  date.day.toString(),
                                  style: TextStyle(
                                    color: isSelected ? Colors.white : theme.colorScheme.onSurface,
                                    fontSize: 20,
                                    fontWeight: FontWeight.bold,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                  const SizedBox(height: 32),

                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16.0),
                    child: Text('Available Caregivers', style: theme.textTheme.titleLarge),
                  ),
                  const SizedBox(height: 12),
                  caregiversAsync.when(
                    loading: () => const Center(child: CircularProgressIndicator()),
                    error: (err, _) => Padding(
                      padding: const EdgeInsets.all(16.0),
                      child: Text('Error: $err'),
                    ),
                    data: (caregivers) => SizedBox(
                      height: 110,
                      child: ListView.builder(
                        scrollDirection: Axis.horizontal,
                        padding: const EdgeInsets.symmetric(horizontal: 16),
                        itemCount: caregivers.length,
                        itemBuilder: (context, index) {
                          final caregiver = caregivers[index];
                          final isSelected = selectedCaregiver?.id == caregiver.id;
                          return GestureDetector(
                            onTap: () {
                              setState(() {
                                selectedCaregiver = caregiver;
                                selectedSlot = null;
                              });
                            },
                            child: Container(
                              width: 200,
                              margin: const EdgeInsets.only(right: 16),
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(
                                color: isSelected ? theme.colorScheme.primary.withOpacity(0.05) : theme.cardTheme.color,
                                borderRadius: BorderRadius.circular(16),
                                border: Border.all(
                                  color: isSelected ? theme.colorScheme.primary : Colors.grey[200]!,
                                  width: 2,
                                ),
                              ),
                              child: Row(
                                children: [
                                  CircleAvatar(
                                    backgroundColor: theme.colorScheme.secondary.withOpacity(0.2),
                                    child: Text(
                                      caregiver.name[0],
                                      style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.bold),
                                    ),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      mainAxisAlignment: MainAxisAlignment.center,
                                      children: [
                                        Text(
                                          caregiver.name,
                                          style: const TextStyle(fontWeight: FontWeight.bold),
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                        ),
                                        const SizedBox(height: 4),
                                        Row(
                                          children: const [
                                            Icon(Icons.star, color: Colors.amber, size: 14),
                                            SizedBox(width: 4),
                                            Text('4.8', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                                          ],
                                        ),
                                      ],
                                    ),
                                  )
                                ],
                              ),
                            ),
                          );
                        },
                      ),
                    ),
                  ),
                  const SizedBox(height: 32),

                  if (selectedCaregiver != null) ...[
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 16.0),
                      child: Text('Select Time', style: theme.textTheme.titleLarge),
                    ),
                    const SizedBox(height: 12),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 16.0),
                      child: _buildSlots(),
                    ),
                  ],
                ],
              ),
            ),
          ),
          
          // Sticky Bottom Bar
          Container(
            padding: const EdgeInsets.all(16.0),
            decoration: BoxDecoration(
              color: theme.cardTheme.color,
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withOpacity(0.05),
                  offset: const Offset(0, -4),
                  blurRadius: 16,
                )
              ],
            ),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        'Total Price',
                        style: theme.textTheme.bodySmall,
                      ),
                      Text(
                        '₹${widget.service.price.toStringAsFixed(0)}',
                        style: theme.textTheme.titleLarge?.copyWith(
                          color: theme.colorScheme.primary,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ],
                  ),
                ),
                Expanded(
                  flex: 2,
                  child: ElevatedButton(
                    onPressed: selectedSlot != null ? _addToCart : null,
                    child: const Text('Add to Cart'),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSlots() {
    final params = SlotParams(
      serviceId: widget.service.id,
      caregiverId: selectedCaregiver!.id,
      date: selectedDate,
    );
    final slotsAsync = ref.watch(slotsProvider(params));

    return slotsAsync.when(
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (err, _) => Text('Error: $err'),
      data: (slots) {
        if (slots.isEmpty) {
          return const Padding(
            padding: EdgeInsets.all(16.0),
            child: Text('No slots available for this date'),
          );
        }
        return SlotGrid(
          slots: slots,
          selectedSlot: selectedSlot,
          onSlotSelected: (slot) {
            setState(() => selectedSlot = slot.startTime);
          },
        );
      },
    );
  }

  void _addToCart() {
    final cartItem = CartItem(
      service: widget.service,
      caregiver: selectedCaregiver!,
      date: selectedDate,
      startTime: selectedSlot!,
    );
    ref.read(cartProvider.notifier).addItem(cartItem);

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Added to cart!')),
    );
    Navigator.pop(context);
  }
}

