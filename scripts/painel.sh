#!/usr/bin/env bash
# Sobe tudo o que a rodada real precisa e abre o painel pronto para o pedido (bloco F).
# Uso, no host, na raiz de Isac:
#   ./scripts/painel.sh robot2                       um robô
#   ./scripts/painel.sh robot1 robot2 robot3         a frota
# Opções (antes ou depois dos robôs):
#   --config missao/config/<yaml>   padrão: missao/config/lab.yaml
#   --modelo ep30|final             modelo da OAK-D (padrão ep30)
#   --sem-llm / --sem-visao         como no rodada.sh; pulam a LLM / a visão
#   --descer [robotN ...]           desce tudo: painel e rodada (robôs param onde estão), nó de visão dos robôs
#                                   listados (padrão: todos de robos.sh), container isac-lab (Nav2) e LLM
#   --visao-pronta                  não recarrega o modelo na câmera (já carregado nesta ligação do robô)
#   --visao pc|robo                 pc: YOLO no PC sobre a câmera de fábrica, nada implantado nos robôs (ADR-001);
#                                   robo (padrão até a medida M1): modelo na OAK-D e no_camera.py em cada robô
#   --cameras 'robot1 robot2'       câmeras na página (padrão desde 14/12: nenhuma; só mapa, poses e conversa)
# Ordem: container, painel já no ar (abre o navegador), depois LLM, Nav2, visão e conferir_robos.sh. Cada passo
# anexa uma linha JSON a logs/ambiente-<marca>.jsonl ({passo, robo, ok, detalhe}), que o painel mostra. Falha de um
# robô marca só ele; no fim grava {"pronto":true,"robos":[aprovados]} e o painel sobe a rodada com eles.
# Falha global (container, LLM, Nav2) ou nenhum robô aprovado grava {"pronto":false,"detalhe":...} e sai.
# Encerrar: docker exec isac-lab pkill -f painel/painel.py (cancela a rodada como o Ctrl+C: robôs param onde estão),
# depois docker stop isac-lab (Nav2) e, se quiser, ./scripts/descer.sh --tudo (LLM).
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source scripts/robos.sh   # ips, horizontes

robos=(); config=missao/config/lab.yaml; modelo=ep30; llm=1; visao=1; carregar=1; descer=0; cameras=''; onde=${ISAC_VISAO:-robo}
while (($#)); do
  case $1 in
    --config) config=${2:?Informe o YAML}; shift ;;
    --modelo) modelo=${2:?Informe ep30 ou final}; shift ;;
    --sem-llm) llm=0 ;;
    --sem-visao) visao=0 ;;
    --visao-pronta) carregar=0 ;;
    --visao) onde=${2:?Informe pc ou robo}; [[ $onde == pc || $onde == robo ]] || { echo '--visao pc|robo' >&2; exit 1; }; shift ;;
    --cameras) cameras=${2?Informe os robôs, ex.: 'robot1 robot2'}; shift ;;
    --descer) descer=1 ;;
    *) [[ $1 =~ ^robot[0-9]+$ && -n ${ips[$1]:-} ]] \
         || { echo "Robô ou opção desconhecida: $1 (ips em scripts/robos.sh; opções no começo deste script)" >&2; exit 1; }
       robos+=("$1") ;;
  esac
  shift
done
if ((descer)); then   # peça "voltem para as docas" no chat antes, se os robôs estiverem fora delas
  ((${#robos[@]})) || robos=("${!ips[@]}")
  docker exec isac-lab pkill -INT -f '[p]ainel/painel.py' >/dev/null 2>&1 && sleep 5 || true
  for robo in "${robos[@]}"; do
    ssh -o ConnectTimeout=5 "ubuntu@${ips[$robo]}" 'pkill -f "[v]isao/no_camera.py"' >/dev/null 2>&1 || true
  done
  ./scripts/descer.sh --tudo
  docker stop -t 20 isac-lab >/dev/null 2>&1 && echo 'laboratório (Nav2) encerrado' || echo 'laboratório já estava parado'
  exit 0
fi
((${#robos[@]})) || { echo 'Uso: ./scripts/painel.sh robot1 [robot2 ...] [--sem-llm] [--sem-visao]' >&2; exit 1; }
marca=$(date +%Y%m%d-%H%M%S)
mkdir -p logs; amb=logs/ambiente-$marca.jsonl; : > "$amb"
no_lab() { docker exec -w /work isac-lab /ros_entrypoint.sh "$@"; }
# passo <passo> <robo|""> <true|false|null> <detalhe>: anexa a linha ao jsonl (ok null = em andamento).
passo() {
  python3 -c 'import json,sys; a=sys.argv; print(json.dumps({"passo":a[1],"robo":a[2] or None,"ok":json.loads(a[3]),"detalhe":a[4]}, ensure_ascii=False))' "$@" >> "$amb"
}
ok() { echo "✅ $*"; }
ruim() { echo "❌ $*" >&2; }
# Falha global: registra {"pronto":false} para o painel e sai.
falha() {
  ruim "$*"
  python3 -c 'import json,sys; print(json.dumps({"pronto": False, "detalhe": sys.argv[1]}, ensure_ascii=False))' "$*" >> "$amb"
  exit 1
}

# 1. Container do laboratório, ligado só aos robôs listados.
passo container '' null 'subindo o container isac-lab'
ISAC_DESTACADO=1 ./scripts/lab.sh "${robos[@]}" >/dev/null || falha 'Container isac-lab (ver a mensagem acima).'
passo container '' true "isac-lab para ${robos[*]}"; ok "Container isac-lab para ${robos[*]}"

# 2. Painel já no ar, sem rodada: ele mostra o ambiente e só sobe a rodada quando vier {"pronto":true}.
curl -fsS -m 2 127.0.0.1:8090 >/dev/null 2>&1 && falha 'Já há um painel em 127.0.0.1:8090: feche-o antes (docker exec isac-lab pkill -f painel/painel.py).'
opcoes=(); ((llm)) || opcoes+=(--sem-llm); ((visao)) || opcoes+=(--sem-visao); ((visao)) && opcoes+=(--visao "$onde")
if [[ -n $cameras ]]; then cam="--cameras '$cameras'"; else cam=--sem-cameras; fi
# Sem --sem-rodada: com ele, o painel nunca subia a rodada (F11, apresentação de 11/12).
docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c \
  "python3 painel/painel.py --config $config --robos '${robos[*]}' --ambiente $amb $cam ${opcoes[*]} > logs/painel-$marca.log 2>&1"
for _ in $(seq 20); do curl -fsS -m 2 127.0.0.1:8090 >/dev/null 2>&1 && break; sleep 1; done
curl -fsS -m 2 127.0.0.1:8090 >/dev/null 2>&1 || falha "Painel não respondeu: tail logs/painel-$marca.log"
ok 'Painel em http://127.0.0.1:8090 (a rodada sobe quando o ambiente ficar pronto)'
command -v xdg-open >/dev/null && { xdg-open http://127.0.0.1:8090 >/dev/null 2>&1 & }

# 3. LLM, se ainda não responde.
if ((llm)); then
  passo llm '' null 'verificando a LLM'
  if ! curl -fsS -m 3 127.0.0.1:8080/health >/dev/null 2>&1; then
    ISAC_DESTACADO=1 ./scripts/llm.sh >/dev/null
    echo '   LLM subindo (na 1ª vez baixa o modelo)…'
    for _ in $(seq 300); do curl -fsS -m 2 127.0.0.1:8080/health >/dev/null 2>&1 && break; sleep 2; done
  fi
  curl -fsS -m 3 127.0.0.1:8080/health >/dev/null 2>&1 || falha 'LLM sem resposta em 127.0.0.1:8080/health: docker logs isac-llm'
  passo llm '' true 'LLM pronta'; ok 'LLM pronta'
fi

# 4. Localização e Nav2: só reaproveita se já no ar para os MESMOS robôs (religar robô pede Nav2 novo).
#    [x]: o padrão não casa com a própria linha do pkill/grep.
passo nav2 '' null 'verificando localização e Nav2'
if no_lab pgrep -af '[s]ubir_lab.sh' 2>/dev/null | grep -Eq "subir_lab\.sh ${robos[*]}( >|$)" \
   && no_lab pgrep -f '[n]av2_lab.launch.py' >/dev/null 2>&1; then
  passo nav2 '' true 'já no ar para os mesmos robôs'; ok 'Localização e Nav2 já no ar (mesmos robôs)'
else
  no_lab pkill -f '[n]av2_lab.launch.py' >/dev/null 2>&1 || true
  no_lab pkill -f '[s]ubir_lab' >/dev/null 2>&1 || true
  sleep 3
  docker exec -d -w /work -e "ISAC_MISSAO_CONFIG=$config" isac-lab /ros_entrypoint.sh \
    bash -c "bash missao/subir_lab.sh ${robos[*]} > logs/painel-nav2-$marca.log 2>&1"
  espera=$((10 * ${#robos[@]} + 50))
  passo nav2 '' null "subindo; espera de ${espera} s (logs/painel-nav2-$marca.log)"
  echo "   Localização e Nav2 subindo; espera de ${espera} s (logs/painel-nav2-$marca.log)…"
  sleep "$espera"
  no_lab pgrep -f '[n]av2_lab.launch.py' >/dev/null 2>&1 || falha "Nav2 caiu: tail logs/painel-nav2-$marca.log"
  passo nav2 '' true 'no ar'; ok 'Localização e Nav2 no ar'
fi

# 5. Visão: modelo na câmera e o nó que junta cor e posição. Falha de um robô não para os outros.
visao_robo() {
  local robo=$1 ip=${ips[$1]}
  if ((carregar)); then ./scripts/implantar_visao.sh "$robo" "$modelo" || { erro='implantar_visao.sh falhou'; return 1; }; fi
  # [v]isao: o padrão não casa com a própria linha do ssh (o pkill se matava no ensaio 1.5).
  ssh "ubuntu@$ip" 'pkill -f "[v]isao/no_camera.py"; sleep 1' || true
  ssh "ubuntu@$ip" "cd ~/isac_visao && setsid nohup bash -c \"source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/$robo -p modelo:=\\\$HOME/isac_visao/$modelo.json -p horizonte:=${horizontes[$robo]:-313} -p fotos:=\\\$HOME/isac_visao/fotos\" > no_camera.log 2>&1 < /dev/null &" || { erro='ssh falhou'; return 1; }
  sleep 3
  ssh "ubuntu@$ip" 'pgrep -f "[v]isao/no_camera.py" >/dev/null' || { erro="nó não ficou de pé (ssh ubuntu@$ip tail ~/isac_visao/no_camera.log)"; return 1; }
}
if ((visao)) && [[ $onde == pc ]]; then
  passo visao '' true 'no PC (visao/no_pc.py sobe com a rodada); nada implantado nos robôs'; ok 'Visão no PC: nada a implantar'
elif ((visao)); then
  for robo in "${robos[@]}"; do
    erro=''; passo visao "$robo" null 'implantando'
    if visao_robo "$robo"; then passo visao "$robo" true 'nó no ar'; ok "Visão do $robo"
    else passo visao "$robo" false "$erro"; ruim "Visão do $robo: $erro"; fi
  done
fi

# 6. Conferência (só leitura) e lista dos aprovados. Com --sem-visao os itens no_camera(...) e camera não reprovam.
passo conferir '' null 'conferindo odom, dock_status, TF e visão'
conferencia=$(./scripts/conferir_robos.sh "${robos[@]}" || true); echo "$conferencia"
aprovados=()
for robo in "${robos[@]}"; do
  linha=$(grep -m1 "^$robo " <<< "$conferencia" || true)
  itens=$(sed -E 's/^[^ ]+ FALHOU: ?//; s/^[^ ]+ ok$//' <<< "$linha")
  # Sem visão, nem no_camera.py nem o TF da câmera (item camera) reprovam. Com a visão no PC, só o no_camera.py
  # (não roda no robô); o TF da câmera continua necessário para pôr o objeto no chão.
  ((visao)) || itens=$(sed -E 's/no_camera\([^)]*\)//g; s/(^| )camera( |$)/ /g; s/ +//g' <<< "$itens")
  [[ $onde == pc ]] && itens=$(sed -E 's/no_camera\([^)]*\)//g; s/ +/ /g' <<< "$itens")
  if [[ -n $linha && -z ${itens// /} ]]; then aprovados+=("$robo"); passo conferir "$robo" true ok
  else passo conferir "$robo" false "${itens:-sem resposta da conferência}"; ruim "$robo reprovado: ${itens:-sem resposta}"; fi
done
((${#aprovados[@]})) || falha 'Nenhum robô passou na conferência.'
python3 -c 'import json,sys; print(json.dumps({"pronto": True, "robos": sys.argv[1:]}))' "${aprovados[@]}" >> "$amb"
ok "Ambiente pronto com ${aprovados[*]}: o painel sobe a rodada e espera o pedido no chat"
