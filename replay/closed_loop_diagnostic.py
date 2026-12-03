#!/usr/bin/env python3
"""Offline kinematic planner tracking diagnostic; not a flight simulator.

Feeds one frozen, world-frame RGB-D point cloud repeatedly and simulates a
bounded point vehicle following PositionCommand. Does not simulate sensing,
vehicle attitude, dynamics, or obstacle visibility; do not use on hardware.
"""
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import Odometry, Path as RosPath
from quadrotor_msgs.msg import PositionCommand
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import String
from tf2_ros import StaticTransformBroadcaster

ROOT = Path('/workspace')
SOURCE = ROOT / 'data/replay/results/ArchVizTinyHouseDay-fridge-continuous/ros-results.json'
FRAME = ROOT / 'data/replay/pilot/frames-house-continuous/ArchVizTinyHouseDay_P005_000005_fridge.npz'
OUTPUT = ROOT / 'data/replay/results/ArchVizTinyHouseDay-fridge-kinematic'


def limit(v, maximum):
    norm = np.linalg.norm(v)
    return v if norm <= maximum else v * (maximum / norm)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records = json.loads(SOURCE.read_text())
    source = next(x for x in records if x['goals'])
    goal = np.asarray(source['goals'][0], dtype=float)
    frame = np.load(FRAME)
    position = frame['position'].astype(float).copy()
    quat = frame['body_q'].astype(float)
    x, y, z, w = quat
    rotation = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    cloud = frame['cloud'].astype('<f4').tobytes()
    cloud_count = len(frame['cloud'])
    log = open(OUTPUT / 'planner.log', 'w')
    planner = subprocess.Popen(['ros2', 'run', 'mira_vln_ego', 'lidar_planner', '--ros-args', '-r', 'cloud:=/cloud_registered', '-r', 'odom:=/lio/odometry', '--params-file', '/workspace/mira_vln/config/lidar_planner.yaml', '-p', 'publish_debug_path:=true'], stdout=log, stderr=subprocess.STDOUT)
    rclpy.init()
    node = Node('offline_point_mass_diagnostic')
    odom_pub = node.create_publisher(Odometry, '/lio/odometry', qos_profile_sensor_data)
    cloud_pub = node.create_publisher(PointCloud2, '/cloud_registered', qos_profile_sensor_data)
    goal_pub = node.create_publisher(PoseStamped, '/vln/goal', 10)
    static = StaticTransformBroadcaster(node)
    mount = TransformStamped(); mount.header.frame_id = 'base_link'; mount.child_frame_id = 'lidar_link'; mount.transform.rotation.w = 1.; mount.header.stamp = node.get_clock().now().to_msg(); static.sendTransform(mount)
    velocity = np.zeros(3)
    state = {'command': None, 'events': [], 'path': [], 'trace': [], 'goal_sent': False}
    def command_cb(msg):
        state['command'] = {'position': [msg.position.x, msg.position.y, msg.position.z], 'velocity': [msg.velocity.x, msg.velocity.y, msg.velocity.z]}
    def status_cb(msg):
        state['events'].append({'time_s': time.monotonic() - started, 'status': msg.data})
    def path_cb(msg):
        state['path'].append([[p.pose.position.x, p.pose.position.y, p.pose.position.z] for p in msg.poses])
    node.create_subscription(PositionCommand, '/vln/pos_cmd', command_cb, 10)
    node.create_subscription(String, '/vln/goal_status', status_cb, 10)
    node.create_subscription(RosPath, '/vln/debug_path', path_cb, 10)
    started = previous = time.monotonic(); next_sensor = started; next_trace = started
    try:
        while time.monotonic() - started < 25:
            rclpy.spin_once(node, timeout_sec=.005)
            now = time.monotonic(); dt = min(now - previous, .05); previous = now
            cmd = state['command']
            if cmd:
                desired = limit(np.asarray(cmd['velocity']) + 2.0 * (np.asarray(cmd['position']) - position), .3)
                velocity += limit(desired - velocity, .5 * dt)
                position += velocity * dt
            if now >= next_sensor:
                stamp = node.get_clock().now().to_msg()
                msg = PointCloud2(); msg.header.stamp = stamp; msg.header.frame_id = 'odom'; msg.height = 1; msg.width = cloud_count; msg.is_bigendian = False; msg.is_dense = True; msg.point_step = 12; msg.row_step = 12 * cloud_count
                msg.fields = [PointField(name=n, offset=i*4, datatype=PointField.FLOAT32, count=1) for i, n in enumerate(('x', 'y', 'z'))]; msg.data = cloud
                odom = Odometry(); odom.header.stamp = stamp; odom.header.frame_id = 'odom'; odom.child_frame_id = 'base_link'
                odom.pose.pose.position.x, odom.pose.pose.position.y, odom.pose.pose.position.z = map(float, position)
                odom.pose.pose.orientation.x, odom.pose.pose.orientation.y, odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = map(float, quat)
                body_velocity = rotation.T @ velocity
                odom.twist.twist.linear.x, odom.twist.twist.linear.y, odom.twist.twist.linear.z = map(float, body_velocity)
                cloud_pub.publish(msg); odom_pub.publish(odom); next_sensor = now + .1
            if not state['goal_sent'] and now - started > 3:
                msg = PoseStamped(); msg.header.frame_id = 'odom'; msg.header.stamp = node.get_clock().now().to_msg(); msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = map(float, goal); msg.pose.orientation.w = 1.
                goal_pub.publish(msg); state['goal_sent'] = True
            if now >= next_trace:
                state['trace'].append({'time_s': now-started, 'position': position.tolist(), 'velocity': velocity.tolist(), 'command': cmd})
                next_trace = now + .05
            if any(e['status'] == 'reached' or e['status'].startswith(('rejected:', 'failed:')) for e in state['events']):
                break
        result = {'method': 'offline kinematic point vehicle; static repeated RGB-D cloud; fixed attitude; direct recorded gate goal', 'source_frame': source['frame'], 'goal': goal.tolist(), 'events': state['events'], 'paths': state['path'], 'trace': state['trace'], 'final_goal_distance_m': float(np.linalg.norm(position-goal)), 'limitations': ['not closed-loop rendering or new sensor observations', 'not drone dynamics, collision proof or flight', 'goal taken from prior retimestamped VLM replay']}
        (OUTPUT / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps({k: result[k] for k in ('method', 'events', 'final_goal_distance_m')}), flush=True)
    finally:
        node.destroy_node(); rclpy.shutdown(); planner.terminate()
        try: planner.wait(timeout=5)
        except subprocess.TimeoutExpired: planner.kill(); planner.wait()
        log.close()


if __name__ == '__main__':
    main()
