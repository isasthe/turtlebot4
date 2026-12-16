"""Localização (AMCL) e Nav2 de um robô no PC: os launches oficiais do TurtleBot 4, um remap e uma camada a menos.

O remap tira os nós do PC do tópico global /parameter_events. No ensaio de 10/12, a captura do Wi-Fi
mostrou que esse tópico (confiável, assinado por todo nó do Humble) gerava ~12 000 heartbeats/s do
PC para os nós do robô e saturava o Wi-Fi. Os parâmetros continuam acessíveis pelos serviços de cada nó.

O costmap local fica sem o mapa (static_layer): só o laser e a inflação, como no nav2_params.yaml oficial
do nav2_bringup; o global continua com o mapa. Em 15/12 (E22), o robot1 travou duas vezes entre pés de
cadeira que estavam no mapa de 07/12 e não estavam mais ali: o centro do robô ficou a 0,17 m de um pixel
ocupado (raio 0,175 m), o laser via 0,36 m livres, e o DWB, o giro e a ré recusaram tudo. Limpar o costmap
não adianta, porque a camada do mapa volta do mapa. O resto do nav2.yaml do TurtleBot 4 fica igual.
Uso: ros2 launch missao/nav2_lab.launch.py namespace:=/robot2 map:=<yaml>
"""
import tempfile

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import SetRemap


def parametros_nav2(tb4):
    """O nav2.yaml do TurtleBot 4 com o costmap local sem o static_layer, num arquivo temporário."""
    with open(f'{tb4}/config/nav2.yaml') as f:
        parametros = yaml.safe_load(f)
    local = parametros['local_costmap']['local_costmap']['ros__parameters']
    local['plugins'] = [p for p in local['plugins'] if p != 'static_layer']
    local.pop('static_layer', None)
    with tempfile.NamedTemporaryFile('w', prefix='nav2-lab-', suffix='.yaml', delete=False) as f:
        yaml.safe_dump(parametros, f)
    return f.name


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
            incluir('nav2.launch.py', namespace=ns, params_file=parametros_nav2(tb4)),
        ]),
    ])
