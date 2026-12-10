#!/usr/bin/env bash
# Sobe tudo o que a rodada real precisa e abre o painel pronto para o pedido (bloco F).
# Uso, no host, na raiz de Isac:
#   ./scripts/painel.sh robot2                       um robô
#   ./scripts/painel.sh robot1 robot2 robot3         a frota
# Opções (antes ou depois dos robôs):
#   --config missao/config/<yaml>   padrão: missao/config/lab.yaml
#   --modelo ep30|final             modelo da OAK-D (padrão ep30)
#   --sem-llm / --sem-visao         como no rodada.sh; pulam a LLM / a visão
#   --visao-pronta                  não recarrega o modelo na câmera (já carregado nesta ligação do robô)
# São os passos do docs/guias/como-rodar-real.md, na mesma ordem: container, LLM, Nav2, visão, painel.
# O painel sobe a rodada (missao/rodada.sh --aguardar), que dá a pose inicial e espera o pedido no chat.
# Encerrar: docker exec isac-lab pkill -f painel/painel.py (cancela a rodada como o Ctrl+C: robôs param onde estão),
# depois docker stop isac-lab (Nav2) e, se quiser, ./scripts/descer.sh --tudo (LLM).
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source scripts/robos.sh   # ips, horizontes

robos=(); config=missao/config/lab.yaml; modelo=ep30; llm=1; visao=1; carregar=1
while (($#)); do
  case $1 in
    --config) config=${2:?Informe o YAML}; shift ;;
    --modelo) modelo=${2:?Informe ep30 ou final}; shift ;;
    --sem-llm) llm=0 ;;
    --sem-visao) visao=0 ;;
    --visao-pronta) carregar=0 ;;
    robot[0-9]) robos+=("$1") ;;
    *) echo "Opção desconhecida: $1 (ver o começo de scripts/painel.sh)" >&2; exit 1 ;;
  esac
  shift
done
((${#robos[@]})) || { echo 'Uso: ./scripts/painel.sh robot1 [robot2 robot3] [--sem-llm] [--sem-visao]' >&2; exit 1; }
marca=$(date +%Y%m%d-%H%M%S)
mkdir -p logs
ok() { echo "✅ $*"; }
falha() { echo "❌ $*" >&2; exit 1; }
no_lab() { docker exec -w /work isac-lab /ros_entrypoint.sh "$@"; }

# 1. Container do laboratório, ligado só aos robôs listados.
ISAC_DESTACADO=1 ./scripts/lab.sh "${robos[@]}" >/dev/null || falha 'Container isac-lab (ver a mensagem acima).'
ok "Container isac-lab para ${robos[*]}"

# 2. LLM, se ainda não responde.
if ((llm)); then
  if ! curl -fsS -m 3 127.0.0.1:8080/health >/dev/null 2>&1; then
    ISAC_DESTACADO=1 ./scripts/llm.sh >/dev/null
    echo '   LLM subindo (na 1ª vez baixa o modelo)…'
    for _ in $(seq 300); do curl -fsS -m 2 127.0.0.1:8080/health >/dev/null 2>&1 && break; sleep 2; done
  fi
  curl -fsS -m 3 127.0.0.1:8080/health >/dev/null 2>&1 || falha 'LLM sem resposta em 127.0.0.1:8080/health: docker logs isac-llm'
  ok 'LLM pronta'
fi

# 3. Localização e Nav2 no PC, se ainda não estão no ar. A pose inicial vem depois, do preparar.sh da rodada;
#    em 10/12 (B6) a ordem que funcionou foi subir, esperar ~1 min e só então dar a pose.
if no_lab pgrep -f nav2_lab.launch.py >/dev/null 2>&1; then
  ok 'Localização e Nav2 já no ar'
else
  docker exec -d -w /work -e "ISAC_MISSAO_CONFIG=$config" isac-lab /ros_entrypoint.sh \
    bash -c "bash missao/subir_lab.sh ${robos[*]} > logs/painel-nav2-$marca.log 2>&1"
  espera=$((10 * ${#robos[@]} + 50))
  echo "   Localização e Nav2 subindo; espera de ${espera} s antes da pose inicial (logs/painel-nav2-$marca.log)…"
  sleep "$espera"
  no_lab pgrep -f nav2_lab.launch.py >/dev/null 2>&1 || falha "Nav2 caiu: tail logs/painel-nav2-$marca.log"
  ok 'Localização e Nav2 no ar'
fi

# 4. Visão: modelo na câmera e o nó que junta cor e posição, em cada robô.
if ((visao)); then
  for robo in "${robos[@]}"; do
    ip=${ips[$robo]}
    if ((carregar)); then
      ./scripts/implantar_visao.sh "$robo" "$modelo" || falha "Visão do $robo: implantar_visao.sh falhou"
    fi
    # [v]isao: o padrão não casa com a própria linha do ssh (o pkill se matava no ensaio 1.5).
    ssh "ubuntu@$ip" 'pkill -f "[v]isao/no_camera.py"; sleep 1' || true
    ssh "ubuntu@$ip" "cd ~/isac_visao && setsid nohup bash -c \"source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/$robo -p modelo:=\\\$HOME/isac_visao/$modelo.json -p horizonte:=${horizontes[$robo]:-313} -p fotos:=\\\$HOME/isac_visao/fotos\" > no_camera.log 2>&1 < /dev/null &"
    sleep 3
    ssh "ubuntu@$ip" 'pgrep -f "[v]isao/no_camera.py" >/dev/null' || falha "Nó de visão do $robo não ficou de pé: ssh ubuntu@$ip tail ~/isac_visao/no_camera.log"
    ok "Visão do $robo"
  done
fi

# 5. Painel (sobe a rodada esperando o pedido).
curl -fsS -m 2 127.0.0.1:8090 >/dev/null 2>&1 && falha 'Já há um painel em 127.0.0.1:8090: feche-o antes (docker exec isac-lab pkill -f painel/painel.py).'
opcoes=(); ((llm)) || opcoes+=(--sem-llm); ((visao)) || opcoes+=(--sem-visao)
docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c \
  "python3 painel/painel.py --config $config --robos '${robos[*]}' ${opcoes[*]} > logs/painel-$marca.log 2>&1"
for _ in $(seq 20); do curl -fsS -m 2 127.0.0.1:8090 >/dev/null 2>&1 && break; sleep 1; done
curl -fsS -m 2 127.0.0.1:8090 >/dev/null 2>&1 || falha "Painel não respondeu: tail logs/painel-$marca.log"
ok 'Painel em http://127.0.0.1:8090 — a rodada sobe e espera o pedido no chat'
command -v xdg-open >/dev/null && xdg-open http://127.0.0.1:8090 >/dev/null 2>&1 &
