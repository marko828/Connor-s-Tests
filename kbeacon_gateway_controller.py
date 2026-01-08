#!/usr/bin/env python3
"""
KBeacon Gateway MQTT Controller
Send ring commands to beacons through KBeacon gateways using MQTT
"""

import json
import time
import random
from typing import List, Dict, Any, Optional
import paho.mqtt.client as mqtt


class KBeaconGatewayController:
    """
    Controller for sending commands to KBeacons through KGateway using MQTT protocol.
    
    Based on KGateway API documentation - Section 3.2.1.1 Modify KBeacon parameters
    """
    
    # MQTT Topics
    TOPIC_SUBSCRIBE = "subaction"  # Gateway listens to this
    TOPIC_PUBLISH = "pubaction"    # Gateway publishes to this
    
    # Default beacon password (16 ASCII 0s)
    DEFAULT_PASSWORD = "0000000000000000"
    
    def __init__(self, mqtt_broker: str, mqtt_port: int = 1883, 
                 mqtt_username: Optional[str] = None, 
                 mqtt_password: Optional[str] = None,
                 use_tls: bool = False):
        """
        Initialize the gateway controller.
        
        Args:
            mqtt_broker: MQTT broker address
            mqtt_port: MQTT broker port (default 1883)
            mqtt_username: Optional MQTT username
            mqtt_password: Optional MQTT password
            use_tls: Use TLS/SSL encryption (default False, set True for port 8883)
        """
        self.broker = mqtt_broker
        self.port = mqtt_port
        self.username = mqtt_username
        self.password = mqtt_password
        self.use_tls = use_tls
        
        self.client = mqtt.Client()
        self.responses = {}  # Store responses keyed by sequence number
        self.connected = False
        
        # Set up callbacks
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        
        # Set credentials if provided
        if mqtt_username and mqtt_password:
            self.client.username_pw_set(mqtt_username, mqtt_password)
        
        # Enable TLS if requested
        if use_tls:
            import ssl
            self.client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLS)
            self.client.tls_insecure_set(False)
    
    def _on_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker"""
        if rc == 0:
            print(f"✓ Connected to MQTT broker at {self.broker}:{self.port}")
            self.connected = True
            # Subscribe to the pubaction topic to receive responses from gateways
            client.subscribe(self.TOPIC_PUBLISH)
            print(f"✓ Subscribed to topic: {self.TOPIC_PUBLISH}")
        else:
            print(f"✗ Failed to connect to MQTT broker. Return code: {rc}")
            self.connected = False
    
    def _on_message(self, client, userdata, msg):
        """Callback when message received from gateway"""
        try:
            payload = json.loads(msg.payload.decode())
            
            if payload.get("msg") == "dAck":
                seq = payload.get("seq")
                mac = payload.get("mac")
                gmac = payload.get("gmac")
                rslt = payload.get("rslt")
                cause = payload.get("cause")
                
                print(f"\n📨 Response from gateway {gmac}:")
                print(f"   Beacon MAC: {mac}")
                print(f"   Sequence: {seq}")
                print(f"   Result: {rslt}")
                print(f"   Cause: {cause} ({self._get_cause_description(cause)})")
                
                # Store response
                if seq not in self.responses:
                    self.responses[seq] = []
                self.responses[seq].append(payload)
                
        except json.JSONDecodeError:
            print(f"✗ Failed to decode message: {msg.payload}")
        except Exception as e:
            print(f"✗ Error processing message: {e}")
    
    def _on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from MQTT broker"""
        self.connected = False
        if rc != 0:
            print(f"✗ Unexpected disconnection from MQTT broker")
    
    def connect(self, timeout: int = 10) -> bool:
        """
        Connect to the MQTT broker.
        
        Args:
            timeout: Connection timeout in seconds
            
        Returns:
            True if connected successfully
        """
        try:
            self.client.connect(self.broker, self.port, 60)
            self.client.loop_start()
            
            # Wait for connection
            start_time = time.time()
            while not self.connected and (time.time() - start_time) < timeout:
                time.sleep(0.1)
            
            return self.connected
        except Exception as e:
            print(f"✗ Error connecting to MQTT broker: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from the MQTT broker"""
        self.client.loop_stop()
        self.client.disconnect()
        print("✓ Disconnected from MQTT broker")
    
    def _generate_sequence(self) -> int:
        """Generate a unique sequence number for tracking requests"""
        return random.randint(1000, 9999)
    
    def _get_cause_description(self, cause: int) -> str:
        """Get human-readable description of cause code"""
        causes = {
            0: "Command executed successfully",
            1: "Command received but not yet executed",
            129: "Execution failed (see error codes section 5.2)"
        }
        return causes.get(cause, f"Unknown cause code: {cause}")
    
    def ring_beacon(self, beacon_mac: str, 
                   ring_time: int = 10000,
                   ring_type: int = 2,
                   led_on: int = 200,
                   led_off: int = 1800,
                   password: str = DEFAULT_PASSWORD) -> int:
        """
        Send ring command to a specific beacon through the gateway.
        
        Args:
            beacon_mac: MAC address of the beacon (e.g., "405192f98100")
            ring_time: Duration to ring in milliseconds (default 10000 = 10 seconds)
            ring_type: Type of alert (0x1=beep, 0x2=beep alert, 0x4=vibrate)
            led_on: LED on time in ms (when ring_type is 0x0 or 0x2)
            led_off: LED off time in ms (when ring_type is 0x0 or 0x2)
            password: Beacon password (default is 16 zeros)
            
        Returns:
            Sequence number for tracking the response
        """
        seq = self._generate_sequence()
        
        # Construct the message according to API documentation
        message = {
            "msg": "dData",
            "mac": beacon_mac,
            "seq": seq,
            "auth1": password,
            "dType": "json",
            "data": {
                "msg": "ring",
                "ringTime": ring_time,
                "ringType": ring_type,
                "ledOn": led_on,
                "ledOff": led_off
            }
        }
        
        # Publish to subaction topic (gateways listen to this)
        payload = json.dumps(message)
        result = self.client.publish(self.TOPIC_SUBSCRIBE, payload)
        
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(f"\n📤 Ring command sent to beacon {beacon_mac}")
            print(f"   Sequence: {seq}")
            print(f"   Ring time: {ring_time}ms")
            print(f"   Ring type: {ring_type}")
            return seq
        else:
            print(f"✗ Failed to send command. Error code: {result.rc}")
            return -1
    
    def ring_multiple_beacons(self, beacon_macs: List[str],
                             ring_time: int = 10000,
                             ring_type: int = 2,
                             led_on: int = 200,
                             led_off: int = 1800,
                             password: str = DEFAULT_PASSWORD,
                             delay_between: float = 0.5) -> List[int]:
        """
        Send ring command to multiple beacons.
        
        Args:
            beacon_macs: List of beacon MAC addresses
            ring_time: Duration to ring in milliseconds
            ring_type: Type of alert
            led_on: LED on time in ms
            led_off: LED off time in ms
            password: Beacon password
            delay_between: Delay between commands in seconds
            
        Returns:
            List of sequence numbers
        """
        sequences = []
        
        print(f"\n🔔 Ringing {len(beacon_macs)} beacon(s)...")
        
        for beacon_mac in beacon_macs:
            seq = self.ring_beacon(
                beacon_mac=beacon_mac,
                ring_time=ring_time,
                ring_type=ring_type,
                led_on=led_on,
                led_off=led_off,
                password=password
            )
            sequences.append(seq)
            
            # Small delay to avoid overwhelming the gateways
            if delay_between > 0:
                time.sleep(delay_between)
        
        return sequences
    
    def configure_beacon(self, beacon_mac: str, 
                        config_data: Dict[str, Any],
                        password: str = DEFAULT_PASSWORD) -> int:
        """
        Send configuration to a beacon.
        
        Args:
            beacon_mac: MAC address of the beacon
            config_data: Configuration dictionary (e.g., {"name": "MyBeacon"})
            password: Beacon password
            
        Returns:
            Sequence number for tracking the response
        """
        seq = self._generate_sequence()
        
        # Construct the message according to API documentation
        message = {
            "msg": "dData",
            "mac": beacon_mac,
            "seq": seq,
            "auth1": password,
            "dType": "json",
            "data": {
                "msg": "cfg",
                **config_data  # Merge config data
            }
        }
        
        payload = json.dumps(message)
        result = self.client.publish(self.TOPIC_SUBSCRIBE, payload)
        
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(f"\n📤 Configuration sent to beacon {beacon_mac}")
            print(f"   Sequence: {seq}")
            print(f"   Config: {config_data}")
            return seq
        else:
            print(f"✗ Failed to send configuration. Error code: {result.rc}")
            return -1
    
    def get_beacon_parameters(self, beacon_mac: str,
                             parameter_type: int = 1,
                             password: str = DEFAULT_PASSWORD) -> int:
        """
        Request beacon parameters.
        
        Args:
            beacon_mac: MAC address of the beacon
            parameter_type: Type of parameters to retrieve
            password: Beacon password
            
        Returns:
            Sequence number for tracking the response
        """
        seq = self._generate_sequence()
        
        message = {
            "msg": "dData",
            "mac": beacon_mac,
            "seq": seq,
            "auth1": password,
            "dType": "json",
            "data": {
                "msg": "getPara",
                "type": parameter_type
            }
        }
        
        payload = json.dumps(message)
        result = self.client.publish(self.TOPIC_SUBSCRIBE, payload)
        
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(f"\n📤 Parameter request sent to beacon {beacon_mac}")
            print(f"   Sequence: {seq}")
            return seq
        else:
            print(f"✗ Failed to send request. Error code: {result.rc}")
            return -1
    
    def wait_for_responses(self, sequence_numbers: List[int], 
                          timeout: int = 30,
                          expected_responses: int = 2) -> Dict[int, List[Dict]]:
        """
        Wait for responses from gateways.
        
        Args:
            sequence_numbers: List of sequence numbers to wait for
            timeout: Maximum time to wait in seconds
            expected_responses: Expected number of responses per sequence (2: initial ack + final result)
            
        Returns:
            Dictionary of responses keyed by sequence number
        """
        print(f"\n⏳ Waiting for responses (timeout: {timeout}s)...")
        
        start_time = time.time()
        while (time.time() - start_time) < timeout:
            # Check if we have enough responses
            all_complete = True
            for seq in sequence_numbers:
                if seq not in self.responses or len(self.responses[seq]) < expected_responses:
                    all_complete = False
                    break
            
            if all_complete:
                print("✓ All responses received")
                break
            
            time.sleep(0.5)
        
        # Return collected responses
        result = {}
        for seq in sequence_numbers:
            if seq in self.responses:
                result[seq] = self.responses[seq]
        
        return result


def load_beacon_config_from_json(json_file: str) -> Dict[str, Any]:
    """
    Load beacon configuration from a JSON file.
    
    Args:
        json_file: Path to JSON configuration file
        
    Returns:
        Configuration dictionary
    """
    with open(json_file, 'r') as f:
        return json.load(f)


# Example usage
if __name__ == "__main__":
    # Configuration
    MQTT_BROKER = "your-mqtt-broker.com"  # Replace with your MQTT broker address
    MQTT_PORT = 1883
    MQTT_USERNAME = None  # Optional
    MQTT_PASSWORD = None  # Optional
    
    # List of beacon MAC addresses to ring
    BEACON_MACS = [
        "405192f98100",
        "D926CCDE1327",
        # Add more beacon MAC addresses here
    ]
    
    # Create controller
    controller = KBeaconGatewayController(
        mqtt_broker=MQTT_BROKER,
        mqtt_port=MQTT_PORT,
        mqtt_username=MQTT_USERNAME,
        mqtt_password=MQTT_PASSWORD
    )
    
    # Connect to MQTT broker
    if controller.connect():
        try:
            # Example 1: Ring multiple beacons
            sequences = controller.ring_multiple_beacons(
                beacon_macs=BEACON_MACS,
                ring_time=10000,  # 10 seconds
                ring_type=2,      # Beep alert only
                led_on=200,       # LED on for 200ms
                led_off=1800,     # LED off for 1800ms
                delay_between=0.5 # Wait 0.5s between each command
            )
            
            # Wait for responses
            responses = controller.wait_for_responses(sequences, timeout=30)
            
            # Display results
            print("\n" + "="*50)
            print("COMMAND RESULTS:")
            print("="*50)
            for seq, resp_list in responses.items():
                print(f"\nSequence {seq}:")
                for resp in resp_list:
                    print(f"  - Gateway: {resp.get('gmac')}")
                    print(f"    Result: {resp.get('rslt')}")
                    print(f"    Cause: {resp.get('cause')}")
            
            # Example 2: Configure a beacon
            # config_seq = controller.configure_beacon(
            #     beacon_mac="405192f98100",
            #     config_data={"name": "MyBeacon", "txPower": 0}
            # )
            
            # Example 3: Get beacon parameters
            # param_seq = controller.get_beacon_parameters(
            #     beacon_mac="405192f98100"
            # )
            
        finally:
            # Keep connection open to receive all responses
            time.sleep(5)
            controller.disconnect()
    else:
        print("Failed to connect to MQTT broker")
