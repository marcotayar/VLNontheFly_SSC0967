#!/usr/bin/env python3
from collections import deque

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo, PointCloud2
from sensor_msgs_py.point_cloud2 import dtype_from_fields
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

from projection import approach, decision, rotation, surface


def stamp(msg):
    return msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec


def position(transform):
    t = transform.translation
    return np.array([t.x, t.y, t.z])


class RegionGate(Node):
    def __init__(self):
        super().__init__('region_gate')
        params = dict(world_frame='odom', body_frame='base_link',
                      camera_frame='front_camera_optical_frame', max_result_age_s=3.0,
                      scan_tolerance_s=0.12, accumulation_s=0.0, min_pixels=5,
                      min_depth_m=0.25, max_depth_m=4.0, min_confidence=0.5,
                      standoff_m=0.8, max_goal_distance_m=1.5, consistency_required=3)
        self.cfg = {k: self.declare_parameter(k, v).value for k, v in params.items()}
        c = self.cfg
        if not (0 < c['min_depth_m'] < c['max_depth_m'] and 0 < c['min_pixels'] and
                0 < c['consistency_required'] and 0 < c['max_goal_distance_m'] and
                0 < c['standoff_m'] and 0 <= c['min_confidence'] <= 1 and
                0 <= c['accumulation_s'] <= 1 and 0 < c['scan_tolerance_s'] and
                0 < c['max_result_age_s'] <= 5):
            raise ValueError('invalid region gate limits')
        self.clouds = deque(maxlen=96)
        self.cameras = deque(maxlen=240)
        self.tf = Buffer()
        self.listener = TransformListener(self.tf, self)
        self.cell = None
        self.votes = self.last_stamp = 0
        self.waiting = False
        self.goal = self.create_publisher(PoseStamped, '/vln/goal', 1)
        self.state = self.create_publisher(String, '~/status', 10)
        self.create_subscription(PointCloud2, '/cloud_registered', self.scan, qos_profile_sensor_data)
        self.create_subscription(CameraInfo, '/front_camera/rect/camera_info', self.cameras.append, qos_profile_sensor_data)
        self.create_subscription(String, '/region_inference/result', self.result, 10)
        self.create_subscription(String, '/vln/goal_status', self.status, 10)

    def scan(self, cloud):
        if cloud.header.frame_id != self.cfg['world_frame'] or not cloud.width:
            return
        self.clouds.append(cloud)

    def status(self, msg):
        if msg.data == 'reached' or msg.data.startswith(('rejected:', 'failed:')):
            self.waiting = False
            self.votes = 0

    def hold(self, reason):
        self.votes = 0
        self.state.publish(String(data=reason))

    def result(self, msg):
        if self.waiting:
            return
        c = self.cfg
        choice = decision(msg.data, c['min_confidence'])
        if choice is None:
            return self.hold('no_confident_region')
        ns, frame, width, height, cell = choice
        now = self.get_clock().now().nanoseconds
        if not self.last_stamp < ns <= now or now - ns > c['max_result_age_s'] * 1e9:
            return self.hold('stale_result')
        if ns - self.last_stamp > c['max_result_age_s'] * 1e9:
            self.votes = 0
        self.last_stamp = ns
        info = next((m for m in reversed(self.cameras) if stamp(m) == ns), None)
        if (frame != c['camera_frame'] or info is None or info.header.frame_id != frame or
                (info.width, info.height) != (width, height) or
                not np.isfinite(info.k).all() or min(info.k[0], info.k[4]) <= 0):
            return self.hold('no_matching_rectified_calibration')
        nearest = min(self.clouds, key=lambda m: abs(stamp(m) - ns), default=None)
        if nearest is None or abs(stamp(nearest) - ns) > c['scan_tolerance_s'] * 1e9:
            return self.hold('no_synchronized_scan')
        scans = [nearest] if not c['accumulation_s'] else [m for m in self.clouds if
                stamp(nearest) - c['accumulation_s'] * 1e9 <= stamp(m) <= stamp(nearest)]
        at = Time(nanoseconds=ns, clock_type=self.get_clock().clock_type)
        world, body = c['world_frame'], c['body_frame']
        if not all(self.tf.can_transform(world, f, at) for f in (frame, body)):
            return self.hold('missing_image_time_tf')
        camera = self.tf.lookup_transform(world, frame, at).transform
        origin = position(self.tf.lookup_transform(world, body, at).transform)
        clouds = []
        for scan in scans:
            dtype = dtype_from_fields(scan.fields, scan.point_step).newbyteorder('>' if scan.is_bigendian else '<')
            if not {'x', 'y', 'z'}.issubset(dtype.names):
                return self.hold('invalid_xyz_fields')
            data = np.ndarray((scan.height, scan.width), dtype=dtype, buffer=scan.data,
                              strides=(scan.row_step, scan.point_step))
            clouds.append(np.column_stack([data[k].ravel() for k in ('x', 'y', 'z')]))
        points = clouds[0] if len(clouds) == 1 else np.concatenate(clouds)
        target = surface(points, position(camera), rotation(camera.rotation), info.k,
                         width, height, cell, c['min_depth_m'], c['max_depth_m'], c['min_pixels'])
        if target is None:
            return self.hold('insufficient_lidar_support')
        xyz = approach(origin, target, c['standoff_m'], c['max_goal_distance_m'])
        if xyz is None:
            return self.hold('within_standoff')
        self.votes = self.votes + 1 if cell == self.cell else 1
        self.cell = cell
        if self.votes < c['consistency_required']:
            return
        goal = PoseStamped()
        goal.header.frame_id = world
        goal.header.stamp = self.get_clock().now().to_msg()
        goal.pose.position.x, goal.pose.position.y, goal.pose.position.z = xyz.tolist()
        goal.pose.orientation.w = 1.0
        if not self.goal.get_subscription_count():
            return self.hold('no_planner')
        self.goal.publish(goal)
        self.state.publish(String(data='goal_sent'))
        self.waiting = True


def main():
    rclpy.init()
    node = RegionGate()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
