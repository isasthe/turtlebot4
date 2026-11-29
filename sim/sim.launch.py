"""Bringup local de Isac sobre os launches oficiais do TurtleBot 4 Humble."""

from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


SIM = 'turtlebot4_ignition_bringup'
NAV = 'turtlebot4_navigation'
SPAWNS = (('0.0', '0.0'), ('0.0', '1.0'), ('0.0', '2.0'))


def official_launch(package, filename, **arguments):
    path = PathJoinSubstitution([FindPackageShare(package), 'launch', filename])
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(path),
        launch_arguments=arguments.items(),
    )


def launch_robots(context):
    count = int(LaunchConfiguration('robos').perform(context))
    robots = []
    for index in range(1, count + 1):
        # Create 3 starts the wheel controller in an OnProcessExit handler.
        # A separate launch retains this robot's arguments until that handler runs.
        robots.append(ExecuteProcess(
            name=f'robot{index}', output='screen',
            cmd=[
                'ros2', 'launch', SIM, 'turtlebot4_spawn.launch.py',
                # ROS adds the slash. Gazebo also uses this value in model names.
                f'namespace:=robot{index}',
                ['model:=', LaunchConfiguration('model')],
                ['world:=', LaunchConfiguration('world')],
                ['map:=', LaunchConfiguration('map')],
                'use_sim_time:=true', 'localization:=true', 'nav2:=true',
                'slam:=false', 'rviz:=false',
                *[[f'{axis}:=', LaunchConfiguration(f'{axis}{index}')]
                  for axis in ('x', 'y', 'yaw')],
            ],
        ))
    return robots


def generate_launch_description():
    default_map = PathJoinSubstitution([
        FindPackageShare(NAV), 'maps', [LaunchConfiguration('world'), '.yaml'],
    ])
    rviz_config = Path(__file__).with_name('frota.rviz')
    arguments = [
        DeclareLaunchArgument('robos', default_value='3', choices=['1', '2', '3']),
        DeclareLaunchArgument('world', default_value='warehouse'),
        DeclareLaunchArgument('map', default_value=default_map,
                              description='YAML do mapa de ocupação do mundo escolhido.'),
        DeclareLaunchArgument('model', default_value='standard', choices=['standard', 'lite']),
        DeclareLaunchArgument('rviz', default_value='true', choices=['true', 'false']),
    ]
    for index, (x, y) in enumerate(SPAWNS, start=1):
        arguments.extend([
            DeclareLaunchArgument(f'x{index}', default_value=x),
            DeclareLaunchArgument(f'y{index}', default_value=y),
            DeclareLaunchArgument(f'yaw{index}', default_value='0.0'),
        ])

    return LaunchDescription([
        *arguments,
        official_launch(
            SIM, 'ignition.launch.py', world=LaunchConfiguration('world'),
            model=LaunchConfiguration('model'), use_sim_time='true',
        ),
        OpaqueFunction(function=launch_robots),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', str(rviz_config)],
            parameters=[{'use_sim_time': True}],
            # Use a single TF tree to anchor "map"; AMCL poses arrive already in map.
            remappings=[('/tf', '/robot1/tf'), ('/tf_static', '/robot1/tf_static')],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
