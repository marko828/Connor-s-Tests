// lib/services/mqtt_service.dart

import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';

import '../config/app_config.dart';

class MqttService {
  late MqttServerClient _client;
  bool _connected = false;

  bool get isConnected => _connected;

  Future<void> connect({required String clientId}) async {
    _client = MqttServerClient(mqttHost, clientId);
    _client.port = mqttPort;
    _client.secure = true;
    _client.logging(on: false);
    _client.keepAlivePeriod = 30;

    _client.securityContext = SecurityContext.defaultContext;

    _client.onDisconnected = () {
      debugPrint('MQTT disconnected');
      _connected = false;
    };

    final connMess = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .authenticateAs(mqttUsername, mqttPassword)
        .startClean()
        .withWillQos(MqttQos.atLeastOnce);

    _client.connectionMessage = connMess;

    try {
      debugPrint('Connecting to MQTT broker $mqttHost:$mqttPort...');
      await _client.connect();
      _connected = true;
      debugPrint('MQTT connected');
      
      // Subscribe to gateway responses
      _subscribeToGatewayResponses();
    } catch (e) {
      debugPrint('MQTT connection failed: $e');
      _client.disconnect();
      _connected = false;
    }
  }

  /// Subscribe to gateway response topic to receive command acknowledgments
  void _subscribeToGatewayResponses() {
    if (!_connected) return;
    
    const topic = 'pubaction';
    _client.subscribe(topic, MqttQos.atLeastOnce);
    
    _client.updates!.listen((List<MqttReceivedMessage<MqttMessage>> messages) {
      for (var message in messages) {
        final recMess = message.payload as MqttPublishMessage;
        final payload = MqttPublishPayload.bytesToStringAsString(recMess.payload.message);
        
        try {
          final data = jsonDecode(payload);
          if (data['msg'] == 'dAck') {
            final mac = data['mac'];
            final cause = data['cause'];
            final gmac = data['gmac'];
            final result = data['rslt'];
            
            if (cause == 0) {
              debugPrint('✓ Beacon $mac command executed successfully via gateway $gmac');
            } else if (cause == 1) {
              debugPrint('⏳ Gateway $gmac received command for beacon $mac');
            } else {
              debugPrint('✗ Beacon $mac command failed (cause: $cause) via gateway $gmac');
            }
          }
        } catch (e) {
          debugPrint('Error parsing gateway response: $e');
        }
      }
    });
  }

  Future<void> publishSighting({
    required String customerAccount,
    required String sourceId,
    required String beaconMac,
    required int rssi,
    String? uuid,
    String? phoneModel,
    double? gpsLat,
    double? gpsLon,
    int? accuracyMeters,
  }) async {
    if (!_connected) {
      debugPrint('MQTT not connected, skipping publish');
      return;
    }

    final topic = 'customers/$customerAccount/phones/$sourceId/sightings';

    final payloadMap = <String, dynamic>{
      'beacon_mac': beaconMac,
      'rssi': rssi,
      'uuid': uuid,
      'gps_lat': gpsLat,
      'gps_lon': gpsLon,
      'accuracy_meters': accuracyMeters,
      'phone_model': phoneModel,
      'ts': DateTime.now().toUtc().toIso8601String(),
    };

    final payload = jsonEncode(payloadMap);

    final builder = MqttClientPayloadBuilder();
    builder.addUTF8String(payload);

    try {
      _client.publishMessage(topic, MqttQos.atLeastOnce, builder.payload!);
    } catch (e) {
      debugPrint('Error publishing MQTT message: $e');
    }
  }

  /// Send ring command to a beacon through KBeacon Gateway
  /// 
  /// This sends a command to the 'subaction' topic which all gateways listen to.
  /// Only the gateway(s) in range of the specified beacon will execute the command.
  /// 
  /// Parameters:
  /// - [beaconMac]: MAC address of the beacon (e.g., "BC57291D4887")
  /// - [ringTime]: Duration to ring in milliseconds (default: 10000 = 10 seconds)
  /// - [ringType]: Type of alert (1=beep, 2=beep alert, 4=vibrate, default: 2)
  /// - [ledOn]: LED on time in ms (default: 200)
  /// - [ledOff]: LED off time in ms (default: 1800)
  /// - [password]: Beacon password (default: "0000000000000000" - 16 ASCII zeros)
  Future<bool> ringBeacon({
    required String beaconMac,
    int ringTime = 10000,
    int ringType = 2,
    int ledOn = 200,
    int ledOff = 1800,
    String password = '0000000000000000',
  }) async {
    if (!_connected) {
      debugPrint('MQTT not connected, cannot send ring command');
      return false;
    }

    // Generate sequence number for tracking
    final seq = DateTime.now().millisecondsSinceEpoch % 10000;

    // Format beacon MAC (remove colons if present)
    final cleanMac = beaconMac.replaceAll(':', '').toUpperCase();

    // Construct message according to KGateway API
    final message = {
      'msg': 'dData',
      'mac': cleanMac,
      'seq': seq,
      'auth1': password,
      'dType': 'json',
      'data': {
        'msg': 'ring',
        'ringTime': ringTime,
        'ringType': ringType,
        'ledOn': ledOn,
        'ledOff': ledOff,
      }
    };

    final payload = jsonEncode(message);
    final builder = MqttClientPayloadBuilder();
    builder.addUTF8String(payload);

    try {
      // Publish to 'subaction' topic (gateways listen to this)
      const topic = 'subaction';
      _client.publishMessage(topic, MqttQos.atLeastOnce, builder.payload!);
      
      debugPrint('🔔 Ring command sent to beacon $cleanMac (seq: $seq)');
      debugPrint('   Ring time: ${ringTime}ms, Ring type: $ringType');
      return true;
    } catch (e) {
      debugPrint('Error sending ring command: $e');
      return false;
    }
  }

  /// Send configuration command to a beacon
  Future<bool> configureBeacon({
    required String beaconMac,
    required Map<String, dynamic> config,
    String password = '0000000000000000',
  }) async {
    if (!_connected) {
      debugPrint('MQTT not connected, cannot send config command');
      return false;
    }

    final seq = DateTime.now().millisecondsSinceEpoch % 10000;
    final cleanMac = beaconMac.replaceAll(':', '').toUpperCase();

    final message = {
      'msg': 'dData',
      'mac': cleanMac,
      'seq': seq,
      'auth1': password,
      'dType': 'json',
      'data': {
        'msg': 'cfg',
        ...config,
      }
    };

    final payload = jsonEncode(message);
    final builder = MqttClientPayloadBuilder();
    builder.addUTF8String(payload);

    try {
      const topic = 'subaction';
      _client.publishMessage(topic, MqttQos.atLeastOnce, builder.payload!);
      
      debugPrint('⚙️  Config command sent to beacon $cleanMac (seq: $seq)');
      return true;
    } catch (e) {
      debugPrint('Error sending config command: $e');
      return false;
    }
  }

  /// Get beacon parameters
  Future<bool> getBeaconParameters({
    required String beaconMac,
    int parameterType = 1,
    String password = '0000000000000000',
  }) async {
    if (!_connected) {
      debugPrint('MQTT not connected, cannot get parameters');
      return false;
    }

    final seq = DateTime.now().millisecondsSinceEpoch % 10000;
    final cleanMac = beaconMac.replaceAll(':', '').toUpperCase();

    final message = {
      'msg': 'dData',
      'mac': cleanMac,
      'seq': seq,
      'auth1': password,
      'dType': 'json',
      'data': {
        'msg': 'getPara',
        'type': parameterType,
      }
    };

    final payload = jsonEncode(message);
    final builder = MqttClientPayloadBuilder();
    builder.addUTF8String(payload);

    try {
      const topic = 'subaction';
      _client.publishMessage(topic, MqttQos.atLeastOnce, builder.payload!);
      
      debugPrint('📊 Get parameters command sent to beacon $cleanMac (seq: $seq)');
      return true;
    } catch (e) {
      debugPrint('Error sending get parameters command: $e');
      return false;
    }
  }

  void dispose() {
    if (_connected) {
      _client.disconnect();
      _connected = false;
    }
  }
}
