"""Synthetic integration test: publish synchronized data through the real gate."""
import json
import time
import unittest
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import TransformStamped, PoseStamped
from sensor_msgs.msg import CameraInfo, PointCloud2
from sensor_msgs_py.point_cloud2 import create_cloud_xyz32
from std_msgs.msg import String, Header
from tf2_ros import StaticTransformBroadcaster
from region_gate import RegionGate

class GatePipelineTest(unittest.TestCase):
    def test_three_fenced_answers_with_synchronized_sensors_generate_goal(self):
        rclpy.init()
        gate = RegionGate()
        client = Node('gate_pipeline_test')
        goals = []
        goal_sub = client.create_subscription(PoseStamped, '/vln/goal', goals.append, 10)
        pub_result = client.create_publisher(String, '/region_inference/result', 10)
        pub_cam = client.create_publisher(CameraInfo, '/front_camera/rect/camera_info', qos_profile_sensor_data)
        pub_cloud = client.create_publisher(PointCloud2, '/cloud_registered', qos_profile_sensor_data)
        broadcaster = StaticTransformBroadcaster(client)
        def spin(seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                rclpy.spin_once(client, timeout_sec=0.01)
                rclpy.spin_once(gate, timeout_sec=0.01)
        try:
            transforms=[]
            for child,x in [('front_camera_optical_frame',1.0), ('base_link',0.0)]:
                t=TransformStamped();t.header.frame_id='odom';t.child_frame_id=child
                t.header.stamp=client.get_clock().now().to_msg();t.transform.translation.x=x;t.transform.rotation.w=1.0
                transforms.append(t)
            broadcaster.sendTransform(transforms)
            spin(0.8)
            self.assertGreater(pub_result.get_subscription_count(), 0)
            self.assertGreater(gate.goal.get_subscription_count(), 0)
            for _ in range(3):
                stamp=client.get_clock().now().to_msg()
                cam=CameraInfo();cam.header.stamp=stamp;cam.header.frame_id='front_camera_optical_frame';cam.width=120;cam.height=90
                cam.k=[120.,0.,60.,0.,120.,45.,0.,0.,1.]
                header=Header();header.stamp=stamp;header.frame_id='odom'
                cloud=create_cloud_xyz32(header, [[1.36+i*.02,0.,2.] for i in range(7)])
                pub_cam.publish(cam);pub_cloud.publish(cloud);spin(0.15)
                payload={'text':'```json\n{"region":"MIDDLE-RIGHT","confidence":"0.8"}\n```',
                         'prompt_mode':'region','stamp_sec':stamp.sec,'stamp_nanosec':stamp.nanosec,
                         'frame_id':'front_camera_optical_frame','image_width':120,'image_height':90}
                pub_result.publish(String(data=json.dumps(payload)));spin(0.25)
            spin(0.3)
            self.assertEqual(len(goals),1)
            self.assertEqual(goals[0].header.frame_id,'odom')
            self.assertGreater(goals[0].pose.position.x,0.0)
        finally:
            client.destroy_subscription(goal_sub);gate.destroy_node();client.destroy_node();rclpy.try_shutdown()

if __name__ == '__main__': unittest.main()
