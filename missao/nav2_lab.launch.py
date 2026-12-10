"""Localização (AMCL) e Nav2 de um robô no PC: os launches oficiais do TurtleBot 4 e um remap.

O remap tira os nós do PC do tópico global /parameter_events. No ensaio de 10/12, a captura do Wi-Fi
mostrou que esse tópico (confiável, assinado por todo nó do Humble) gerava ~12 000 heartbeats/s do
PC para os nós do robô e saturava o Wi-Fi. Os parâmetros continuam acessíveis pelos serviços de cada nó.
Uso: ros2 launch missao/nav2_lab.launch.py namespace:=/robot2 map:=<yaml>
"""
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import SetRemap


def generate_launch_description():
    tb4 = get_package_share_directory('turtlebot4_navigation')
    ns = LaunchConfiguration('namespace')

    def incluir(launch, **argumentos):
        return IncludeLaunchDescription(PythonLaunchDescriptionSource(f'{tb4}/launch/{launch}'),
                                        launch_arguments=argumentos.items())

    return LaunchDescription([
        DeclareLaunchArgument('namespace', description='Namespace do robô, ex.: /robot2'),
        DeclareLaunchArgument('map', description='YAML do mapa'),
        GroupAction([
            SetRemap('/parameter_events', [ns, '/parameter_events_pc']),
            incluir('localization.launch.py', namespace=ns, map=LaunchConfiguration('map')),
            incluir('nav2.launch.py', namespace=ns),
        ]),
    ])
