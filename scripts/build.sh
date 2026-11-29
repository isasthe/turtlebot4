#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
build_args=(--build-arg "HOST_UID=$(id -u)" --build-arg "HOST_GID=$(id -g)")
for device in /dev/dri/renderD*; do
  if [[ -c "$device" ]]; then
    build_args+=(--build-arg "HOST_RENDER_GID=$(stat -c %g "$device")")
    break
  fi
done

exec docker build "$@" "${build_args[@]}" -t isac-tb4:humble "$repo/docker"
