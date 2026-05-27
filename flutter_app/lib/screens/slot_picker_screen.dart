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

  @override
  Widget build(BuildContext context) {
    final caregiversAsync = ref.watch(caregiversProvider(widget.service.id));

    return Scaffold(
      appBar: AppBar(title: Text(widget.service.name)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Select Date', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            InkWell(
              onTap: () async {
                final picked = await showDatePicker(
                  context: context,
                  initialDate: selectedDate,
                  firstDate: DateTime.now(),
                  lastDate: DateTime.now().add(const Duration(days: 30)),
                );
                if (picked != null) {
                  setState(() {
                    selectedDate = picked;
                    selectedSlot = null;
                  });
                }
              },
              child: Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  border: Border.all(color: Colors.grey),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(DateFormat('EEE, MMM d, yyyy').format(selectedDate)),
                    const Icon(Icons.calendar_today),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 24),

            const Text('Select Caregiver', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            caregiversAsync.when(
              loading: () => const CircularProgressIndicator(),
              error: (err, _) => Text('Error: $err'),
              data: (caregivers) => DropdownButtonFormField<Caregiver>(
                value: selectedCaregiver,
                decoration: const InputDecoration(border: OutlineInputBorder()),
                hint: const Text('Choose a caregiver'),
                items: caregivers.map((c) => DropdownMenuItem(
                  value: c,
                  child: Text(c.name),
                )).toList(),
                onChanged: (caregiver) {
                  setState(() {
                    selectedCaregiver = caregiver;
                    selectedSlot = null;
                  });
                },
              ),
            ),
            const SizedBox(height: 24),

            if (selectedCaregiver != null) ...[
              const Text('Select Time', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              _buildSlots(),
            ],

            const SizedBox(height: 24),

            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: selectedSlot != null ? _addToCart : null,
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.all(16),
                  backgroundColor: Colors.teal,
                  foregroundColor: Colors.white,
                ),
                child: const Text('Add to Cart', style: TextStyle(fontSize: 18)),
              ),
            ),
          ],
        ),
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
          return const Text('No slots available for this date');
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
