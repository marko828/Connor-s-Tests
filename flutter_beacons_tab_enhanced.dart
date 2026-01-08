// lib/features/beacons/beacons_tab.dart

import 'package:flutter/material.dart';

import '../../models/beacon_info.dart';

class BeaconsTab extends StatelessWidget {
  final List<BeaconInfo> beacons;
  final void Function(BeaconInfo beacon) onEditBeacon;
  final void Function(BeaconInfo beacon)? onRingBeacon;  // 👈 NEW: Ring callback

  const BeaconsTab({
    super.key,
    required this.beacons,
    required this.onEditBeacon,
    this.onRingBeacon,  // 👈 NEW: Optional ring callback
  });

  @override
  Widget build(BuildContext context) {
    final list = [...beacons]..sort((a, b) => a.mac.compareTo(b.mac));

    return ListView.builder(
      itemCount: list.length,
      itemBuilder: (context, index) {
        final b = list[index];
        return ListTile(
          leading: const Icon(Icons.bluetooth),
          title: Text(
            b.ownerName != null && b.ownerName!.isNotEmpty
                ? '${b.ownerName} (${b.mac})'
                : b.mac,
          ),
          subtitle: Text('RSSI: ${b.rssi}  Last seen: ${b.lastSeen}'),
          trailing: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              // 👈 NEW: Ring button
              if (onRingBeacon != null)
                IconButton(
                  icon: const Icon(Icons.notifications_active),
                  color: Colors.orange,
                  tooltip: 'Ring Beacon',
                  onPressed: () => _showRingDialog(context, b),
                ),
              // Edit button
              IconButton(
                icon: const Icon(Icons.edit),
                onPressed: () => onEditBeacon(b),
              ),
            ],
          ),
        );
      },
    );
  }

  // 👈 NEW: Show confirmation dialog before ringing
  void _showRingDialog(BuildContext context, BeaconInfo beacon) {
    showDialog(
      context: context,
      builder: (BuildContext context) {
        return AlertDialog(
          title: const Text('Ring Beacon'),
          content: Text(
            'Send ring command to ${beacon.ownerName ?? beacon.mac}?\n\n'
            'The beacon will beep and flash for 10 seconds.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: () {
                Navigator.of(context).pop();
                onRingBeacon?.call(beacon);
                
                // Show confirmation snackbar
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text('Ring command sent to ${beacon.mac}'),
                    duration: const Duration(seconds: 3),
                    action: SnackBarAction(
                      label: 'OK',
                      onPressed: () {},
                    ),
                  ),
                );
              },
              child: const Text('Ring'),
            ),
          ],
        );
      },
    );
  }
}
