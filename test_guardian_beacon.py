#!/usr/bin/env python3
"""
Quick test script for Guardian App - Ring beacon BC57291D4887
This script connects to HiveMQ Cloud and sends a ring command to your beacon.
"""

from kbeacon_gateway_controller import KBeaconGatewayController
import time

# Your HiveMQ Cloud credentials
MQTT_BROKER = "1cc440b35446481ebf2f16e1d34b43ab.s1.eu.hivemq.cloud"
MQTT_PORT = 8883  # Secure port
MQTT_USERNAME = "guardian-app"
MQTT_PASSWORD = "Micgi1075$"

# Your beacon
BEACON_MAC = "BC57291D4887"

def main():
    print("="*60)
    print("Guardian App - Beacon Ring Test")
    print("="*60)
    print(f"\nConnecting to HiveMQ Cloud...")
    print(f"Broker: {MQTT_BROKER}")
    print(f"Port: {MQTT_PORT} (Secure)")
    
    # Create controller with TLS enabled
    controller = KBeaconGatewayController(
        mqtt_broker=MQTT_BROKER,
        mqtt_port=MQTT_PORT,
        mqtt_username=MQTT_USERNAME,
        mqtt_password=MQTT_PASSWORD,
        use_tls=True  # Important: Enable TLS for secure connection
    )
    
    # Connect to MQTT broker
    if controller.connect():
        try:
            print(f"\n✓ Connected successfully!")
            print(f"\n🔔 Sending ring command to beacon {BEACON_MAC}...")
            
            # Send ring command
            seq = controller.ring_beacon(
                beacon_mac=BEACON_MAC,
                ring_time=10000,     # Ring for 10 seconds
                ring_type=2,         # Beep alert only
                led_on=200,          # LED on for 200ms
                led_off=1800         # LED off for 1800ms
            )
            
            if seq > 0:
                print(f"✓ Command sent! Sequence number: {seq}")
                print(f"\n⏳ Waiting for gateway responses...")
                
                # Wait for responses from gateways
                responses = controller.wait_for_responses([seq], timeout=30)
                
                # Display results
                print("\n" + "="*60)
                print("RESULTS:")
                print("="*60)
                
                if seq in responses and responses[seq]:
                    for resp in responses[seq]:
                        gateway = resp.get('gmac', 'Unknown')
                        beacon = resp.get('mac', 'Unknown')
                        result = resp.get('rslt', 'Unknown')
                        cause = resp.get('cause', -1)
                        
                        if cause == 0:
                            print(f"✓ SUCCESS - Beacon {beacon} rang successfully!")
                            print(f"  Gateway: {gateway}")
                        elif cause == 1:
                            print(f"⏳ PENDING - Gateway {gateway} received command")
                            print(f"  Beacon: {beacon}")
                        else:
                            print(f"✗ FAILED - Gateway {gateway}")
                            print(f"  Beacon: {beacon}")
                            print(f"  Cause code: {cause}")
                else:
                    print("⚠️  No responses received from any gateway")
                    print("   Possible reasons:")
                    print("   - No gateways are online")
                    print("   - Beacon is out of range of all gateways")
                    print("   - Wrong beacon MAC address")
            else:
                print("✗ Failed to send command")
                
        except KeyboardInterrupt:
            print("\n\n⚠️  Interrupted by user")
        except Exception as e:
            print(f"\n✗ Error: {e}")
        finally:
            # Give time for final responses
            print("\nWaiting for any final responses...")
            time.sleep(3)
            controller.disconnect()
            print("\n✓ Disconnected from MQTT broker")
    else:
        print("\n✗ Failed to connect to MQTT broker")
        print("\nTroubleshooting:")
        print("1. Check your internet connection")
        print("2. Verify HiveMQ Cloud credentials")
        print("3. Ensure firewall allows outbound connections on port 8883")
    
    print("\n" + "="*60)
    print("Test completed")
    print("="*60)


if __name__ == "__main__":
    main()
