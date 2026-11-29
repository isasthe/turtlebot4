#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo"

image=isac-tb4:humble
docker image inspect "$image" >/dev/null || {
  echo 'Construa a imagem com ./scripts/build.sh.' >&2
  exit 1
}
if docker ps --format '{{.Names}}' | grep -qx isac-sim; then
  echo 'O container isac-sim já está aberto. Digite exit no shell antigo.' >&2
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
isac_xauth=$(mktemp)
trap 'rm -f "$isac_xauth"' EXIT
printf '%s\n' "$cookie" | sed 's/^..../ffff/' | xauth -f "$isac_xauth" nmerge -

mkdir -p logs .cache/ignition
if (($# == 0)); then set -- bash; fi
docker run --rm --init -it --name isac-sim \
  --network host \
  --user "$(id -u):$(id -g)" \
  "${graphics[@]}" \
  -e DISPLAY -e XAUTHORITY=/tmp/isac.xauth -e QT_X11_NO_MITSHM=1 \
  -e HOME=/home/isac -e ROS_LOG_DIR=/work/logs/ros \
  -e ROS_DOMAIN_ID=42 -e ROS_LOCALHOST_ONLY=1 -e IGN_PARTITION=isac_sim \
  --mount "type=bind,src=$repo,dst=/work" \
  --mount "type=bind,src=$repo/.cache/ignition,dst=/home/isac/.ignition" \
  --mount 'type=bind,src=/tmp/.X11-unix,dst=/tmp/.X11-unix,readonly' \
  --mount "type=bind,src=$isac_xauth,dst=/tmp/isac.xauth,readonly" \
  "$image" "$@"
