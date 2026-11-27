from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = Path(get_package_share_directory('mira_vln'))
    keys = ('engine_dir', 'multimodal_engine_dir', 'plugin_path', 'target_object')
    return LaunchDescription([
        *(DeclareLaunchArgument(key) for key in keys),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(str(share / 'launch/lidar_planner.launch.py'))),
        Node(package='mira_vln', executable='region_gate.py', name='region_gate',
             output='screen', parameters=[str(share / 'config/region_gate.yaml')]),
        Node(package='mira_vln', executable='region_inference', name='region_inference',
             output='screen', parameters=[str(share / 'config/inference.yaml'),
                 {k: ParameterValue(LaunchConfiguration(k), value_type=str) for k in keys}]),
    ])
