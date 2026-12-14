#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo"

image=isac-tb4:humble
container=isac-sim
# A simulação usa uma rede Docker própria: o Gazebo e o ROS falam entre si sem
# depender do Wi-Fi do notebook (uma queda de rede derrubava as pontes do Gazebo).
network=(--network isac --hostname isac-sim)
ros_env=(-e "ISAC_LLM_URL=http://isac-llm:8080" -e "ROS_DOMAIN_ID=${ISAC_SIM_DOMAIN_ID:-42}" -e ROS_LOCALHOST_ONLY=0
  -e "IGN_PARTITION=${ISAC_SIM_PARTITION:-isac_sim}"
  -e RMW_IMPLEMENTATION=rmw_cyclonedds_cpp -e CYCLONEDDS_URI=/work/config/cyclonedds-sim.xml)
# Taxa do lidar simulado (o padrão oficial é 62 Hz); ver docker/Dockerfile.
if [[ -n ${ISAC_LIDAR_HZ:-} ]]; then ros_env+=(-e "ISAC_LIDAR_HZ=$ISAC_LIDAR_HZ"); fi
if [[ -n ${ISAC_CREATE3_HZ:-} ]]; then ros_env+=(-e "ISAC_CREATE3_HZ=$ISAC_CREATE3_HZ"); fi
if [[ -n ${ISAC_CAMERA_HZ:-} ]]; then ros_env+=(-e "ISAC_CAMERA_HZ=$ISAC_CAMERA_HZ"); fi
# Keep additional shared memory available to the simulation processes.
sim_options=(--shm-size=512m
  --mount "type=bind,src=$repo/.cache/ignition,dst=/home/isac/.ignition")
if [[ ${1:-} == --lab ]]; then
  shift
  : "${ROS_DOMAIN_ID:?Informe o domínio ROS do robô físico}"
  : "${TB4_NS:?Informe o namespace do robô físico, por exemplo /robot1}"
  if [[ ! $ROS_DOMAIN_ID =~ ^[0-9]+$ ]]; then
    echo 'ROS_DOMAIN_ID deve ser o número configurado no robô.' >&2
    exit 1
  fi
  if [[ ! $TB4_NS =~ ^(/[a-zA-Z_][a-zA-Z0-9_]*)+$ ]]; then
    echo 'Use o namespace do robô com barra inicial e sem barra final.' >&2
    exit 1
  fi
  container=isac-lab
  network=(--network host)
  ros_env=(-e ISAC_LAB=1 -e "ROS_DOMAIN_ID=$ROS_DOMAIN_ID" -e "TB4_NS=$TB4_NS" -e ROS_LOCALHOST_ONLY=0
    -e RMW_IMPLEMENTATION -e ROS_DISCOVERY_SERVER -e ROS_SUPER_CLIENT -e ISAC_FROTA -e ISAC_DESCOBERTA)
  sim_options=()
fi
docker image inspect "$image" >/dev/null || {
  echo 'Construa a imagem com ./scripts/build.sh.' >&2
  exit 1
}
if docker ps --format '{{.Names}}' | grep -Fxq "$container"; then
  echo "O container $container já está aberto. Encerre-o antes de reabrir." >&2
  exit 1
fi
: "${DISPLAY:?Abra um terminal na sessão gráfica Linux}"
command -v xauth >/dev/null || { echo 'Instale xauth no host.' >&2; exit 1; }
[[ -d /tmp/.X11-unix ]] || { echo 'Socket X11 indisponível no host.' >&2; exit 1; }

# Keep the setup that worked on the notebook and allow rendering on other hosts.
graphics=(-e LIBGL_ALWAYS_SOFTWARE=1)
if [[ ${ISAC_RENDER:-auto} != software ]]; then
  for device in /dev/dri/renderD*; do
    [[ -c "$device" ]] || continue
    graphics=(--device /dev/dri:/dev/dri)
    for node in /dev/dri/card* /dev/dri/renderD*; do
      if [[ -c "$node" ]]; then graphics+=(--group-add "$(stat -c %g "$node")"); fi
    done
    break
  done
fi

cookie=$(xauth nlist "$DISPLAY")
[[ -n "$cookie" ]] || { echo 'Sem cookie X11 para DISPLAY.' >&2; exit 1; }
mkdir -p logs .cache/ignition
# O cookie fica em .cache para continuar válido com o container destacado.
isac_xauth=$repo/.cache/$container.xauth
rm -f "$isac_xauth"
printf '%s\n' "$cookie" | sed 's/^..../ffff/' | xauth -f "$isac_xauth" nmerge - 2>/dev/null

if [[ ${network[1]} == isac ]] && ! docker network inspect isac >/dev/null 2>&1; then
  docker network create isac >/dev/null
fi
# ISAC_DESTACADO=1 deixa o container rodando em segundo plano, como o up.sh do Vidal.
modo=(-it)
if [[ ${ISAC_DESTACADO:-0} == 1 ]]; then modo=(-d); fi
if (($# == 0)); then set -- bash; fi
docker run --rm --init "${modo[@]}" --name "$container" \
  "${network[@]}" \
  --user "$(id -u):$(id -g)" \
  "${graphics[@]}" \
  -e DISPLAY -e XAUTHORITY=/tmp/isac.xauth -e QT_X11_NO_MITSHM=1 \
  -e HOME=/home/isac -e ROS_LOG_DIR=/work/logs/ros \
  "${ros_env[@]}" \
  --mount "type=bind,src=$repo,dst=/work" \
  "${sim_options[@]}" \
  --mount 'type=bind,src=/tmp/.X11-unix,dst=/tmp/.X11-unix,readonly' \
  --mount "type=bind,src=$isac_xauth,dst=/tmp/isac.xauth,readonly" \
  "$image" "$@"
