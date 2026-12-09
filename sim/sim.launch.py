"""Bringup local de Isac sobre os launches oficiais do TurtleBot 4 Humble."""

import sys
from pathlib import Path

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction,
    RegisterEventHandler, SetEnvironmentVariable, TimerAction,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit, OnProcessStart
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


SIM = 'turtlebot4_ignition_bringup'
NAV = 'turtlebot4_navigation'
SPAWNS = (('0.0', '0.0'), ('0.0', '1.0'), ('0.0', '2.0'))


def gazebo_sem_janela():
    """Mesmo mundo, recursos e ponte de relógio do ignition.launch.py oficial, só com o servidor.

    Sem a janela 3D, a GPU fica para o lidar dos robôs. O RViz continua mostrando a frota.
    """
    share = FindPackageShare
    recursos = SetEnvironmentVariable('IGN_GAZEBO_RESOURCE_PATH', [
        str(Path(__file__).with_name('mundos')), ':',     # mundos gerados (mapa_para_mundo.py)
        PathJoinSubstitution([share(SIM), 'worlds']), ':',
        PathJoinSubstitution([share('irobot_create_ignition_bringup'), 'worlds']), ':',
        PathJoinSubstitution([share('turtlebot4_description'), '..']), ':',
        PathJoinSubstitution([share('irobot_create_description'), '..'])],
        condition=UnlessCondition(LaunchConfiguration('gazebo_gui')))
    servidor = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([share('ros_ign_gazebo'), 'launch', 'ign_gazebo.launch.py'])),
        launch_arguments=[('ign_args', [LaunchConfiguration('world'), '.sdf', ' -r', ' -s', ' -v 4'])],
        condition=UnlessCondition(LaunchConfiguration('gazebo_gui')))
    relogio = Node(package='ros_gz_bridge', executable='parameter_bridge', name='clock_bridge',
                   output='screen', arguments=['/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock'],
                   condition=UnlessCondition(LaunchConfiguration('gazebo_gui')))
    return [recursos, servidor, relogio]


def ajustar_fisica(context):
    """Passo de física e fator de tempo real opcionais, pelo serviço oficial do Gazebo."""
    passo = LaunchConfiguration('passo_fisica').perform(context)
    fator = LaunchConfiguration('tempo_real').perform(context)
    if not passo and fator == '1.0':
        return []
    passo = passo or '0.003'      # o dos mundos oficiais
    mundo = LaunchConfiguration('world').perform(context)
    return [TimerAction(period=8.0, actions=[ExecuteProcess(
        cmd=['ign', 'service', '-s', f'/world/{mundo}/set_physics',
             '--reqtype', 'ignition.msgs.Physics', '--reptype', 'ignition.msgs.Boolean',
             '--timeout', '5000', '--req', f'max_step_size: {float(passo)}, real_time_factor: {float(fator)}'],
        output='screen')])]


def launch_robots(context):
    count = int(LaunchConfiguration('robos').perform(context))
    robots = []
    for index in range(1, count + 1):
        # Create 3 starts the wheel controller in an OnProcessExit handler.
        # A separate launch retains this robot's arguments until that handler runs.
        robots.append(ExecuteProcess(
            name=f'robot{index}', output='screen',
            additional_env={
                'ISAC_SIM_CAMERA': LaunchConfiguration('cameras'),
                'ISAC_SIM_BOND_TIMEOUT': '25.0' if count == 3 else '4.0',
            },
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
    actions = []
    for index, (robot, next_robot) in enumerate(zip(robots, robots[1:]), start=1):
        wait = ExecuteProcess(
            cmd=[sys.executable, str(Path(__file__).with_name('esperar_robo.py')), f'robot{index}'],
            output='screen',
        )

        def next_on_ready(event, _context, following=next_robot, previous=index):
            if event.returncode == 0:
                return [following]
            # Falha conhecida: o gerenciador de localização desiste quando o map_server
            # demora. Ativa os nós que faltaram e segue; scripts/subir.sh confere todos.
            recuperar = ExecuteProcess(
                cmd=[sys.executable, str(Path(__file__).with_name('retomar_nav2.py')),
                     f'robot{previous}', 'localizacao'],
                output='screen')
            return [recuperar, following]

        actions.extend([
            RegisterEventHandler(OnProcessExit(target_action=wait, on_exit=next_on_ready)),
            RegisterEventHandler(OnProcessStart(target_action=robot, on_start=[wait])),
        ])
    return [*actions, robots[0]]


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
        DeclareLaunchArgument('rviz_config', default_value=str(rviz_config),
                              description='Configuração do RViz. frota-visao.rviz abre também as câmeras.'),
        DeclareLaunchArgument('cameras', default_value='true', choices=['true', 'false'],
                              description='Habilita as câmeras RGB-D no Gazebo.'),
        DeclareLaunchArgument('gazebo_gui', default_value='true', choices=['true', 'false'],
                              description='false roda só o servidor do Gazebo, sem a janela 3D.'),
        DeclareLaunchArgument('passo_fisica', default_value='',
                              description='Passo da física em segundos (o maze usa 0.003). Vazio mantém o mundo.'),
        DeclareLaunchArgument('tempo_real', default_value='1.0',
                              description='Fator de tempo real máximo; acima de 1 a simulação corre mais rápido '
                                          'se o PC aguentar (testes de navegação sem câmera).'),
    ]
    for index, (x, y) in enumerate(SPAWNS, start=1):
        arguments.extend([
            DeclareLaunchArgument(f'x{index}', default_value=x),
            DeclareLaunchArgument(f'y{index}', default_value=y),
            DeclareLaunchArgument(f'yaw{index}', default_value='0.0'),
        ])

    return LaunchDescription([
        *arguments,
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                PathJoinSubstitution([FindPackageShare(SIM), 'launch', 'ignition.launch.py'])),
            launch_arguments={'world': LaunchConfiguration('world'),
                              'model': LaunchConfiguration('model'), 'use_sim_time': 'true'}.items(),
            condition=IfCondition(LaunchConfiguration('gazebo_gui')),
        ),
        *gazebo_sem_janela(),
        OpaqueFunction(function=ajustar_fisica),
        OpaqueFunction(function=launch_robots),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', LaunchConfiguration('rviz_config')],
            parameters=[{'use_sim_time': True}],
            # Use a single TF tree to anchor "map"; AMCL poses arrive already in map.
            remappings=[('/tf', '/robot1/tf'), ('/tf_static', '/robot1/tf_static')],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
