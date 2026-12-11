#!/usr/bin/env bash
# Recarrega o driver da OAK-D com um dos nossos modelos dentro da câmera, ou volta ao de fábrica.
# Serve para testar o detector no robô sem editar /etc nem /opt: reiniciar o robô desfaz.
# Roda NA RASPBERRY, com os .blob e .json em ~/isac_visao: ./carregar_modelo.sh ep30|final|original [parâmetro:=valor ...]
# Os parâmetros extras vão por último ao driver e vencem os de cima (teste de profundidade, 09/12).
modo=${1:?Uso: carregar_modelo.sh ep30|final|original}
source /etc/turtlebot4/setup.bash
export ROS_SUPER_CLIENT=True
ns=$ROBOT_NAMESPACE
pasta=$HOME/isac_visao

# Os mesmos valores do oakd_pro.yaml de fábrica, com os nomes que o driver espera.
params=(camera.i_enable_imu:=false camera.i_enable_ir:=false camera.i_floodlight_brightness:=0
  camera.i_laser_dot_brightness:=100
  rgb.i_board_socket_id:=0 rgb.i_height:=720 rgb.i_width:=1280 rgb.i_interleaved:=false
  rgb.i_max_q_size:=10 rgb.i_enable_preview:=true rgb.i_low_bandwidth:=true
  rgb.i_keep_preview_aspect_ratio:=true rgb.i_publish_topic:=false "rgb.i_resolution:='1080'")
if [[ $modo == original ]]; then
  params+=(camera.i_usb_speed:=SUPER_PLUS camera.i_nn_type:=none camera.i_pipeline_type:=RGB
    rgb.i_preview_size:=250 rgb.i_fps:=30.0)
else
  [[ -f $pasta/$modo.blob && -f $pasta/$modo.json ]] || { echo "Faltam $modo.blob/.json em $pasta" >&2; exit 1; }
  # Acima de 590 px o driver exige sem redimensionar. 10 quadros/s poupam CPU e USB.
  # Energia (07/12, robot3): com profundidade (RGBD, para ter XYZ) a Raspberry cortou a porta USB
  # por excesso de corrente, em USB 3 e em USB 2. Aqui roda só a rede, que devolve caixas 2D.
  params+=(camera.i_nn_type:=rgb camera.i_pipeline_type:=RGB camera.i_usb_speed:=HIGH
    rgb.i_preview_size:=640 rgb.i_fps:=10.0
    "nn.i_nn_config_path:=$pasta/$modo.json" nn.i_disable_resize:=true nn.i_enable_passthrough:=true)
fi

# O modelo roda num container nosso: se a câmera cair, o do TurtleBot não vai junto.
nosso=$ns/isac_oakd_container
descarregar() {  # tira o driver "oakd" do container $1, se ele estiver lá
  local id
  id=$(timeout 60 ros2 component list "$1" --no-daemon --spin-time 20 2>/dev/null | awk -v n="$ns/oakd" '$2 == n {print $1}')
  [[ -z $id ]] && return 0
  timeout 20 ros2 service call "$ns/oakd/stop_camera" std_srvs/srv/Trigger '{}' >/dev/null || true
  timeout 60 ros2 component unload "$1" "$id" --no-daemon --spin-time 20
}
# Nosso container é encerrado, não descarregado: no robot1, o unload do driver terminou em
# falha de segmentação (07/12) e o carregamento seguinte não achava o container.
if pkill -f "[_]_node:=isac_oakd_container"; then
  while pgrep -f "[_]_node:=isac_oakd_container" >/dev/null; do sleep 1; done
  sleep 5  # a câmera reaparece no USB
fi
if [[ $modo == original ]]; then
  # De volta ao container do TurtleBot, como no boot. Se ele tiver caído, só reiniciando o robô.
  destino=$ns/oakd_container
  descarregar "$destino" || exit 1
else
  destino=$nosso
  descarregar "$ns/oakd_container" || exit 1
  setsid nohup ros2 run rclcpp_components component_container --ros-args \
    -r __node:=isac_oakd_container -r "__ns:=$ns" > "$pasta/container.log" 2>&1 < /dev/null &
  sleep 8
fi
params+=("${@:2}")
args=(); for p in "${params[@]}"; do args+=(-p "$p"); done
timeout 90 ros2 component load "$destino" depthai_ros_driver depthai_ros_driver::Camera \
  --node-name oakd --node-namespace "$ns" --no-daemon --spin-time 20 "${args[@]}"
