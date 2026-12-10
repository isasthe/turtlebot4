#!/usr/bin/env bash
# Copia o modelo e o nó de visão para a Raspberry de um robô e carrega o modelo na câmera OAK-D.
# Uso: ./scripts/implantar_visao.sh robot1|robot2|robot3 ep30|final|original   (original: driver de fábrica)
# Uma só conexão SSH; a senha do robô é pedida uma vez, a menos que haja chave (ssh-copy-id ubuntu@<ip>).
# Os IPs (scripts/robos.sh) vêm de DHCP; para um só uso: ISAC_IP=<ip> ./scripts/implantar_visao.sh ...
set -euo pipefail
uso='Uso: ./scripts/implantar_visao.sh robot1|robot2|robot3 ep30|final|original'
robo=${1:?$uso}; modelo=${2:?$uso}
source "$(dirname -- "${BASH_SOURCE[0]}")/robos.sh"   # tabela de IPs (ips)
[[ -n ${ips[$robo]:-} ]] || { echo "$uso" >&2; exit 1; }
[[ $modelo == ep30 || $modelo == final || $modelo == original ]] || { echo "$uso" >&2; exit 1; }
alvo=ubuntu@${ISAC_IP:-${ips[$robo]}}
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
pesos=(); [[ $modelo == original ]] || pesos=("$repo/treino_visao/pesos/oakd/robo/$modelo".{blob,json})
# Pesos fora do git (treino_visao/pesos/): sem eles neste PC, vale o que já está no robô (ensaio 1.5, 10/12);
# o carregar_modelo.sh avisa se faltarem lá também.
if ((${#pesos[@]})) && [[ ! -f ${pesos[0]} || ! -f ${pesos[1]} ]]; then
  echo "Sem $modelo.blob/.json neste PC: usa os que já estão em ~/isac_visao no $robo." >&2
  pesos=()
fi
opcoes=(-o ControlMaster=auto -o ControlPath=/tmp/isac-implantar-%C -o ControlPersist=120 -o StrictHostKeyChecking=accept-new)

ssh "${opcoes[@]}" "$alvo" 'mkdir -p ~/isac_visao/visao ~/isac_visao/missao'
# A mesma árvore de ~/isac_visao que visao/visao.md descreve: o nó de visão importa de missao/.
scp "${opcoes[@]}" "${pesos[@]}" "$repo/visao/carregar_modelo.sh" "$alvo:isac_visao/"
scp "${opcoes[@]}" "$repo"/visao/*.py "$alvo:isac_visao/visao/"
scp "${opcoes[@]}" "$repo"/missao/{__init__,config,detectores,llm,percepcao_camera}.py "$alvo:isac_visao/missao/"
# Relógio diferente entre a Raspberry e o PC quebra o TF da localização.
echo "hora do robô: $(ssh "${opcoes[@]}" "$alvo" "date -u '+%F %T'") UTC   deste PC: $(date -u '+%F %T') UTC"
ssh -t "${opcoes[@]}" "$alvo" "cd ~/isac_visao && ./carregar_modelo.sh $modelo"
[[ $modelo == original ]] || echo "Nó de visão (no robô): cd ~/isac_visao && source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && python3 visao/no_camera.py --ros-args -r __ns:=/$robo -p modelo:=\$HOME/isac_visao/$modelo.json -p horizonte:=${horizontes[$robo]:-313} -p cor:=<cor da garrafa>"
