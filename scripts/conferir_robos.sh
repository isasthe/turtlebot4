#!/usr/bin/env bash
# Conferência de 1 minuto antes de largar a rodada (só leitura; não move robô). Por robô:
# odom e dock_status chegando ao PC (a base Create 3 que para de entregar dados, B6) e o TF do corpo
# (base_link -> câmera, some depois do boot): um nó só, missao/conferir.py, que sai quando tudo chegou.
# Com --camera (visão no robô), também um só no_camera.py com o log andando e a rede da OAK-D publicando.
# Uso: ./scripts/conferir_robos.sh [--camera] robot1 robot2 robot3   (com o isac-lab aberto)
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source scripts/robos.sh                                  # tabela de IPs (ips)
camera=0; [[ ${1:-} == --camera ]] && { camera=1; shift; }
(($#)) || set -- robot1 robot2 robot3
saida=$(mktemp -d)

# Os três itens do PC, de todos os robôs, num nó só (uma linha por robô: "robotN ok" ou "robotN FALHOU: itens", e "AVISO robotN: ..." à parte).
docker exec -w /work isac-lab /ros_entrypoint.sh timeout 60 python3 missao/conferir.py "$@" 2>/dev/null > "$saida/ros"

extra() {  # só com --camera: um no_camera.py aparece como 2 processos; a câmera publica sempre (~10 Hz)
  local robo=$1 falhas=() visao
  visao=$(ssh -o ConnectTimeout=8 "ubuntu@${ips[$robo]}" "pgrep -fc '[v]isao/no_camera.py'" 2>/dev/null)
  [[ $visao == 2 ]] || falhas+=("no_camera($visao processos)")
  docker exec -w /work isac-lab /ros_entrypoint.sh timeout 40 \
    ros2 topic echo "/$robo/oakd/nn/detections" vision_msgs/msg/Detection2DArray --once --field header.stamp --spin-time 10 2>/dev/null \
    | grep -q sec || falhas+=(camera)
  echo "${falhas[*]}" > "$saida/$robo.extra"
}
if ((camera)); then
  for robo in "$@"; do extra "$robo" & done
  wait
fi

for robo in "$@"; do
  linha=$(grep -m1 "^$robo " "$saida/ros" || true)
  [[ -n $linha ]] || linha="$robo FALHOU: sem resposta do conferir.py"
  mais=$(cat "$saida/$robo.extra" 2>/dev/null || true)
  if [[ -n $mais ]]; then   # junta as falhas da câmera às do PC
    [[ $linha == *' ok' ]] && linha="$robo FALHOU: $mais" || linha="$linha $mais"
  fi
  echo "$linha"
done | tee "$saida/final"
grep -h "^AVISO" "$saida/ros" || true   # bateria que não chegou: só avisa, não reprova
echo "Prontos: $(grep -h ' ok$' "$saida/final" | cut -d' ' -f1 | xargs)"
rm -r "$saida"
