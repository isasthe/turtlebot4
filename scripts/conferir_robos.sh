#!/usr/bin/env bash
# Conferência de 1 minuto antes de largar a rodada (só leitura; não move robô). Por robô:
# odom e dock_status chegando ao PC (a base Create 3 que para de entregar dados, B6), TF do corpo
# (base_link -> câmera, some depois do boot) e um só no_camera.py com o log andando.
# Uso: ./scripts/conferir_robos.sh robot1 robot2 robot3   (com o isac-lab aberto e a visão implantada)
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source scripts/robos.sh                                  # tabela de IPs (ips)
(($#)) || set -- robot1 robot2 robot3
saida=$(mktemp -d)

conferir() {
  local robo=$1 falhas=()
  no_lab() { docker exec -w /work isac-lab /ros_entrypoint.sh timeout 30 "$@" 2>/dev/null; }
  no_lab ros2 topic echo "/$robo/odom" --once --field header.stamp --spin-time 10 | grep -q sec || falhas+=(odom)
  no_lab ros2 topic echo "/$robo/dock_status" --once --field is_docked --spin-time 10 \
    | grep -qE 'true|false' || falhas+=(dock_status)
  # tf2_echo não termina sozinho: SIGINT aos 15 s, com saída por linha para não perder o buffer.
  docker exec -w /work isac-lab /ros_entrypoint.sh timeout -s INT 15 stdbuf -oL \
    ros2 run tf2_ros tf2_echo base_link oakd_rgb_camera_optical_frame \
    --ros-args -r tf:="/$robo/tf" -r tf_static:="/$robo/tf_static" 2>/dev/null | grep -q Translation || falhas+=(TF_do_corpo)
  local visao
  visao=$(ssh -o ConnectTimeout=8 "ubuntu@${ips[$robo]}" \
    "echo \$(pgrep -fc '[v]isao/no_camera.py') \$(find ~/isac_visao/no_camera.log -newermt '-10 seconds' | wc -l)" 2>/dev/null)
  # no_camera.py aparece como 2 processos (setsid + python3); o log tem de ter mudado nos últimos 10 s.
  [[ $visao == '2 1' ]] || falhas+=("visão($visao)")
  if ((${#falhas[@]})); then echo "$robo FALHOU: ${falhas[*]}"; else echo "$robo ok"; fi > "$saida/$robo"
}

for robo in "$@"; do conferir "$robo" & done
wait
cat "$saida"/*
echo "Prontos: $(grep -h ' ok$' "$saida"/* | cut -d' ' -f1 | xargs)"
rm -r "$saida"
