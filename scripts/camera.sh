#!/usr/bin/env bash
# Abre a câmera de um robô físico no notebook, para enquadrar, fotografar e depurar a visão.
# Uso: ./scripts/camera.sh fotos|rviz robot1|robot2|robot3
#   fotos  janela ao vivo; as fotos vão para treino_visao/dados/oakd_<robô>/
#   rviz   o mesmo, mais o RViz mostrando a imagem
# Só com o driver de fábrica: se o modelo estiver carregado, rode antes ./scripts/implantar_visao.sh robotN original.
# Liga a câmera em 640x640 e volta a 250x250 ao sair (ela continua ligada).
# Os IPs vêm de DHCP: se mudarem, use ISAC_IP=<ip> ./scripts/camera.sh ...
# Imagem e limites seguem o serviço rviz de ../infra/compose/robo.yaml.
set -euo pipefail
uso='Uso: ./scripts/camera.sh fotos|rviz robot1|robot2|robot3'
modo=${1:?$uso}; robo=${2:?$uso}
[[ $modo == fotos || $modo == rviz ]] || { echo "$uso" >&2; exit 1; }
# O número do robô é o ID do Discovery Server dele, que é a posição na lista.
case $robo in
  robot1) posicao=';' ;;
  robot2) posicao=';;' ;;
  robot3) posicao=';;;' ;;
  *) echo "$uso" >&2; exit 1 ;;
esac
source "$(dirname -- "${BASH_SOURCE[0]}")/robos.sh"   # tabela de IPs (ips)
ip=${ISAC_IP:-${ips[$robo]}}
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$repo/treino_visao/dados/oakd_$robo"
tty=(-i); if [[ -t 0 ]]; then tty=(-it); fi
gpu=()
if [[ -e /dev/dri/renderD128 ]]; then
  gpu=(--device /dev/dri --group-add "$(stat -c %g /dev/dri/renderD128)")
fi

exec docker run --rm --init "${tty[@]}" --name isac-camera \
  --network host --ipc host --user "$(id -u):$(id -g)" \
  --memory 1g --memory-swap 1g "${gpu[@]}" \
  -e DISPLAY -e QT_X11_NO_MITSHM=1 -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
  -e HOME=/tmp -e ROS_LOG_DIR=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
  -e RMW_IMPLEMENTATION=rmw_fastrtps_cpp -e FASTDDS_BUILTIN_TRANSPORTS=UDPv4 \
  -e ROS_DOMAIN_ID=0 -e ROS_SUPER_CLIENT=True -e "ROS_DISCOVERY_SERVER=$posicao$ip:11811;" \
  -e "ROBO=$robo" -e "MODO=$modo" \
  -v "$repo:/work" physical-ai:robo bash -c '
    # "service call" espera o nó aparecer na descoberta; o "ros2 param set" desiste antes disso.
    # A resposta do stop/start às vezes se perde (07/12), então vale o que o camera_info mostra.
    chamar() { timeout "$1" ros2 service call "/$ROBO/oakd/$2" "$3" "$4"; }
    resolucao() {  # o driver só relê o tamanho da prévia quando a câmera reinicia
      chamar 20 stop_camera std_srvs/srv/Trigger "{}" >/dev/null || true
      valor="{type: 2, integer_value: $1}"
      chamar 40 set_parameters rcl_interfaces/srv/SetParameters \
        "{parameters: [{name: rgb.i_preview_width, value: $valor}, {name: rgb.i_preview_height, value: $valor}]}" \
        | grep -q "successful=True" || return 1
      chamar 20 start_camera std_srvs/srv/Trigger "{}" >/dev/null || true
      timeout 30 ros2 topic echo "/$ROBO/oakd/rgb/preview/camera_info" sensor_msgs/msg/CameraInfo \
        --once --qos-reliability best_effort | grep -qx "width: $1"
    }
    echo "Ligando a câmera do $ROBO em 640x640..."
    resolucao 640 || { echo "Sem resposta do $ROBO: confira o IP, o Wi-Fi e se o robô está ligado." >&2; exit 1; }
    trap "echo Voltando a câmera para 250x250...; resolucao 250 || echo NÃO consegui restaurar" EXIT
    if [[ $MODO == rviz ]]; then rviz2 -d /work/sim/camera-lab.rviz & fi
    python3 /work/scripts/fotos.py "$ROBO"
  '
