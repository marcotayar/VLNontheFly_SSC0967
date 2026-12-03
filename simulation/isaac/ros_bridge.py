#!/usr/bin/env python3
"""ROS 2 simulator adapter: exact synchronized RGB, Z depth, calibration and odometry.

Only publishes planner commands to /sim/vln/position_command. Isolate ROS/DDS
from hardware. Output sensor timestamps are preserved, never fabricated.
"""
import copy
import numpy as np
import message_filters
import rclpy
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from quadrotor_msgs.msg import PositionCommand
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image, PointCloud2, PointField
from tf2_ros import TransformBroadcaster
from geometry import depth_to_world, quaternion_matrix


class SimulatorBridge(Node):
    def __init__(self):
        super().__init__('isaac_vln_bridge')
        self.declare_parameter('camera_translation_body', [0., 0., 0.])
        # Optical x right, y down, z forward; body x forward, y left, z up.
        self.declare_parameter('camera_quaternion_body', [-.5, .5, -.5, .5])
        self.declare_parameter('lidar_translation_body', [0., 0., 0.])
        self.declare_parameter('cloud_stride', 4)
        self.cam_p = self.get_parameter('camera_translation_body').value
        self.cam_q = self.get_parameter('camera_quaternion_body').value
        self.lidar_p = self.get_parameter('lidar_translation_body').value
        self.stride = self.get_parameter('cloud_stride').value
        quaternion_matrix(self.cam_q)
        if len(self.cam_p)!=3 or len(self.lidar_p)!=3 or not np.isfinite(self.cam_p).all() or not np.isfinite(self.lidar_p).all() or self.stride < 1:
            raise ValueError('invalid sensor extrinsics or cloud stride')
        self.rgb_out = self.create_publisher(Image, '/front_camera/rect/image_rect', qos_profile_sensor_data)
        self.info_out = self.create_publisher(CameraInfo, '/front_camera/rect/camera_info', qos_profile_sensor_data)
        self.cloud_out = self.create_publisher(PointCloud2, '/cloud_registered', qos_profile_sensor_data)
        self.odom_out = self.create_publisher(Odometry, '/lio/odometry', qos_profile_sensor_data)
        self.cmd_out = self.create_publisher(PositionCommand, '/sim/vln/position_command', 10)
        self.create_subscription(PositionCommand, '/vln/pos_cmd', self.forward_command, 10)
        self.tf = TransformBroadcaster(self)
        self.inputs = [message_filters.Subscriber(self, typ, topic, qos_profile=qos_profile_sensor_data) for typ, topic in [(Image,'/sim/camera/rgb'), (Image,'/sim/camera/depth'), (CameraInfo,'/sim/camera/info'), (Odometry,'/sim/odometry')]]
        self.sync = message_filters.TimeSynchronizer(self.inputs, 12)
        self.sync.registerCallback(self.sensors)
        self.get_logger().info('simulation bridge ready; exact sensor timestamps required')

    def forward_command(self, msg):
        if msg.header.frame_id == 'odom':
            self.cmd_out.publish(msg)

    def sensors(self, rgb, depth, info, odom):
        try:
            if depth.encoding != '32FC1' or depth.is_bigendian or depth.step < depth.width*4:
                raise ValueError('depth must be little-endian 32FC1 optical Z metres')
            if rgb.width != depth.width or rgb.height != depth.height or (info.width,info.height)!=(depth.width,depth.height):
                raise ValueError('RGB, depth, and calibration dimensions must match')
            if odom.header.frame_id != 'odom' or odom.child_frame_id != 'base_link':
                raise ValueError('odometry frames must be odom and base_link')
            if rgb.header.stamp.sec == 0 and rgb.header.stamp.nanosec == 0:
                raise ValueError('zero sensor timestamp')
            array = np.ndarray((depth.height,depth.width),dtype='<f4',buffer=depth.data,strides=(depth.step,4))
            p=odom.pose.pose.position;q=odom.pose.pose.orientation
            cloud=depth_to_world(array, info.k, [p.x,p.y,p.z], [q.x,q.y,q.z,q.w], self.cam_p, self.cam_q, self.stride)
            if not len(cloud): raise ValueError('depth has no valid points')
            transforms=[]
            for parent,child,translation,quat in [('odom','base_link',[p.x,p.y,p.z],[q.x,q.y,q.z,q.w]),('base_link','front_camera_optical_frame',self.cam_p,self.cam_q),('base_link','lidar_link',self.lidar_p,[0.,0.,0.,1.])]:
                tf=TransformStamped();tf.header.stamp=rgb.header.stamp;tf.header.frame_id=parent;tf.child_frame_id=child
                tf.transform.translation.x,tf.transform.translation.y,tf.transform.translation.z=map(float,translation)
                tf.transform.rotation.x,tf.transform.rotation.y,tf.transform.rotation.z,tf.transform.rotation.w=map(float,quat);transforms.append(tf)
            message=PointCloud2();message.header.stamp=depth.header.stamp;message.header.frame_id='odom';message.height=1;message.width=len(cloud);message.is_bigendian=False;message.is_dense=True;message.point_step=12;message.row_step=12*len(cloud);message.fields=[PointField(name=n,offset=i*4,datatype=PointField.FLOAT32,count=1) for i,n in enumerate(('x','y','z'))];message.data=cloud.tobytes()
            camera=copy.deepcopy(info);camera.header.frame_id='front_camera_optical_frame'
            frame=copy.deepcopy(rgb);frame.header.frame_id='front_camera_optical_frame'
            self.tf.sendTransform(transforms);self.info_out.publish(camera);self.odom_out.publish(odom);self.cloud_out.publish(message);self.rgb_out.publish(frame)
        except (ValueError,TypeError,BufferError) as exc:
            self.get_logger().warning(f'dropped simulator sample: {exc}')


def main():
    rclpy.init(); node=SimulatorBridge()
    try: rclpy.spin(node)
    finally: node.destroy_node();rclpy.shutdown()

if __name__=='__main__': main()
