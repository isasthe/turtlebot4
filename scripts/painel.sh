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
#   --visao pc|robo                 pc (padrão desde 18/12): YOLO no PC sobre a câmera de fábrica, nada implantado
#                                   nos robôs (ADR-001); robo (legado): modelo na OAK-D e no_camera.py em cada robô
#   --cameras 'robot1 robot2'       câmeras na página (padrão desde 14/12: nenhuma; só mapa, poses e conversa)
# Ordem: container, painel já no ar (abre o navegador), depois ./scripts/ambiente_lab.sh (LLM, Nav2, visão e
# conferência), que anexa cada passo a logs/ambiente-<marca>.jsonl ({passo, robo, ok, detalhe, segundos}); o painel
# mostra. Falha de um robô marca só ele; no fim grava {"pronto":true,"robos":[aprovados]} e o painel sobe a rodada.
# Encerrar: docker exec isac-lab pkill -f painel/painel.py (cancela a rodada como o Ctrl+C: robôs param onde estão),
# depois docker stop isac-lab (Nav2) e, se quiser, ./scripts/descer.sh --tudo (LLM).
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source scripts/robos.sh   # ips, horizontes

robos=(); config=missao/config/lab.yaml; modelo=ep30; llm=1; visao=1; carregar=1; descer=0; cameras=''; onde=${ISAC_VISAO:-pc}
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
    timeout 30 ssh -o ConnectTimeout=5 -o BatchMode=yes "ubuntu@${ips[$robo]}" 'pkill -f "[v]isao/no_camera.py"' >/dev/null 2>&1 || true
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

# 3 a 6. LLM, Nav2, visão e conferência: o mesmo comando do terminal (./scripts/subir.sh --lab), que grava cada
#        passo e o {"pronto": ...} final no mesmo .jsonl que o painel acompanha (CM9). Idempotente: rodar de novo
#        só refaz o que está ❌.
amb_opcoes=(--config "$config" --modelo "$modelo" --ambiente "$amb" --visao "$onde")
((llm)) || amb_opcoes+=(--sem-llm); ((visao)) || amb_opcoes+=(--sem-visao); ((carregar)) || amb_opcoes+=(--visao-pronta)
if ./scripts/ambiente_lab.sh "${robos[@]}" "${amb_opcoes[@]}"; then
  ok 'Ambiente pronto: o painel sobe a rodada e espera o pedido no chat'
else
  ruim "Ambiente com ❌ (acima). O painel sobe a rodada com os aprovados, se houver; para refazer só o que falhou: ./scripts/subir.sh --lab ${robos[*]} ${amb_opcoes[*]:0:4} ${amb_opcoes[*]:6} (o painel acompanha essa nova subida e sobe a rodada com os aprovados, se a missão ainda não começou)"
fi
