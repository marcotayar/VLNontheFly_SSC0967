"""Standalone ROS integration smoke test; no sensors, network bridge or flight output."""
import json
import time
import unittest

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from region_gate import RegionGate


class GateRosTest(unittest.TestCase):
    def test_gate_accepts_fenced_json_then_holds_without_calibration(self):
        rclpy.init()
        gate = RegionGate()
        client = Node('gate_test_client')
        received = []
        sub = client.create_subscription(String, '/region_gate/status', lambda msg: received.append(msg.data), 10)
        pub = client.create_publisher(String, '/region_inference/result', 10)
        try:
            until = time.monotonic() + 5
            while time.monotonic() < until and (pub.get_subscription_count() < 1 or gate.state.get_subscription_count() < 1):
                rclpy.spin_once(gate, timeout_sec=0.05)
                rclpy.spin_once(client, timeout_sec=0.05)
            self.assertGreater(pub.get_subscription_count(), 0)
            stamp = client.get_clock().now().to_msg()
            payload = {'text': '```json\n{"region":"MIDDLE-CENTER","confidence":"0.8"}\n```',
                       'prompt_mode': 'region', 'stamp_sec': stamp.sec, 'stamp_nanosec': stamp.nanosec,
                       'frame_id': 'front_camera_optical_frame', 'image_width': 640, 'image_height': 480}
            pub.publish(String(data=json.dumps(payload)))
            until = time.monotonic() + 3
            while time.monotonic() < until and not received:
                rclpy.spin_once(gate, timeout_sec=0.05)
                rclpy.spin_once(client, timeout_sec=0.05)
            self.assertEqual(received, ['no_matching_rectified_calibration'])
            received.clear()
            payload['stamp_sec'] -= 4
            pub.publish(String(data=json.dumps(payload)))
            until = time.monotonic() + 3
            while time.monotonic() < until and not received:
                rclpy.spin_once(gate, timeout_sec=0.05)
                rclpy.spin_once(client, timeout_sec=0.05)
            self.assertEqual(received, ['stale_result'])
        finally:
            client.destroy_subscription(sub)
            gate.destroy_node()
            client.destroy_node()
            rclpy.try_shutdown()


if __name__ == '__main__':
    unittest.main()
