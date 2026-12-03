"""Offline ROS smoke test; run only with isolated DDS and no robot connections."""
import time
import rclpy
from nav_msgs.msg import Odometry
from quadrotor_msgs.msg import PositionCommand
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image, PointCloud2
from ros_bridge import SimulatorBridge


def main():
    rclpy.init(); bridge=SimulatorBridge(); probe=Node('isaac_bridge_smoke'); received={}
    def save(name):
        return lambda msg: received.update({name:msg})
    subscriptions=[probe.create_subscription(t,topic,save(name),qos) for t,topic,name,qos in [(Image,'/front_camera/rect/image_rect','rgb',qos_profile_sensor_data),(CameraInfo,'/front_camera/rect/camera_info','info',qos_profile_sensor_data),(PointCloud2,'/cloud_registered','cloud',qos_profile_sensor_data),(Odometry,'/lio/odometry','odom',qos_profile_sensor_data),(PositionCommand,'/sim/vln/position_command','cmd',10)]]
    pubs=[probe.create_publisher(t,topic,qos_profile_sensor_data) for t,topic in [(Image,'/sim/camera/rgb'),(Image,'/sim/camera/depth'),(CameraInfo,'/sim/camera/info'),(Odometry,'/sim/odometry')]]
    cmdpub=probe.create_publisher(PositionCommand,'/vln/pos_cmd',10)
    def spin(sec):
        end=time.monotonic()+sec
        while time.monotonic()<end:rclpy.spin_once(probe,timeout_sec=.01);rclpy.spin_once(bridge,timeout_sec=.01)
    try:
        spin(1.5);stamp=probe.get_clock().now().to_msg()
        rgb=Image();rgb.header.stamp=stamp;rgb.width=4;rgb.height=4;rgb.encoding='rgb8';rgb.step=12;rgb.data=bytes(48)
        depth=Image();depth.header.stamp=stamp;depth.width=4;depth.height=4;depth.encoding='32FC1';depth.step=16
        import numpy as np
        depth.data=np.full((4,4),2,dtype='<f4').tobytes()
        info=CameraInfo();info.header.stamp=stamp;info.width=4;info.height=4;info.k=[2.,0.,2.,0.,2.,2.,0.,0.,1.]
        odom=Odometry();odom.header.stamp=stamp;odom.header.frame_id='odom';odom.child_frame_id='base_link';odom.pose.pose.orientation.w=1.
        for pub,msg in zip(pubs,[rgb,depth,info,odom]):pub.publish(msg)
        command=PositionCommand();command.header.frame_id='odom';command.position.x=1.;cmdpub.publish(command)
        spin(1.0)
        assert set(received)=={'rgb','info','cloud','odom','cmd'},f'missing outputs {received.keys()}'
        assert received['cloud'].width==1 and received['cloud'].header.stamp==stamp
        assert received['rgb'].header.frame_id=='front_camera_optical_frame' and received['cmd'].position.x==1.
        print('PASS: synchronized ROS sensor conversion, timestamps, and simulation command forwarding')
    finally:
        probe.destroy_node();bridge.destroy_node();rclpy.shutdown()

if __name__=='__main__':main()
