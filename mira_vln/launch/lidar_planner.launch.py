from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    config = str(Path(get_package_share_directory('mira_vln')) / 'config/lidar_planner.yaml')
    return LaunchDescription([
        Node(package='mira_vln_ego', executable='lidar_planner', name='lidar_planner', output='screen',
             parameters=[config], remappings=[('cloud', '/cloud_registered'), ('odom', '/lio/odometry')]),
    ])
