import 'package:flutter/material.dart';
import '../models/slot.dart';

class SlotGrid extends StatelessWidget {
  final List<Slot> slots;
  final String? selectedSlot;
  final Function(Slot) onSlotSelected;

  const SlotGrid({
    super.key,
    required this.slots,
    required this.selectedSlot,
    required this.onSlotSelected,
  });

  @override
  Widget build(BuildContext context) {
    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 4,
        childAspectRatio: 2,
        crossAxisSpacing: 8,
        mainAxisSpacing: 8,
      ),
      itemCount: slots.length,
      itemBuilder: (context, index) {
        final slot = slots[index];
        final isSelected = slot.startTime == selectedSlot;
        return GestureDetector(
          onTap: () => onSlotSelected(slot),
          child: Container(
            decoration: BoxDecoration(
              color: isSelected ? Colors.teal : Colors.grey[200],
              borderRadius: BorderRadius.circular(8),
            ),
            alignment: Alignment.center,
            child: Text(
              slot.displayTime,
              style: TextStyle(
                color: isSelected ? Colors.white : Colors.black87,
                fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
              ),
            ),
          ),
        );
      },
    );
  }
}
