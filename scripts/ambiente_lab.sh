#!/usr/bin/env bash
# Prepara o laboratório para a rodada, num comando e sem ssh à mão (ADR-003; spec pós-apresentação, passo 3).
# Uso, no host, na raiz de Isac (o ./scripts/subir.sh --lab e o ./scripts/painel.sh chamam este):
#   ./scripts/ambiente_lab.sh robot1 robot2 robot3 [--visao pc|robo] [--sem-llm] [--sem-visao] [--visao-pronta]
#                             [--modelo ep30|final] [--config missao/config/lab.yaml] [--ambiente logs/ambiente-X.jsonl]
# Idempotente: cada passo confere antes de agir, e rodar de novo só refaz o que está ❌ (CM5, CM6).
# Passos: container isac-lab, LLM, Nav2 de cada robô (em paralelo, até o lifecycle `active`), visão (com --visao robo)
# e conferência. Uma linha ✅/❌ por passo com a duração; cada passo também vai ao .jsonl (SB4), que o painel mostra.
# No fim grava {"pronto": true|false, "robos": [aprovados]}. Sai com 0 só se todos os passos derem ✅ (CM4).
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source scripts/robos.sh   # ips, horizontes

robos=(); config=missao/config/lab.yaml; modelo=ep30; llm=1; visao=1; carregar=1; onde=${ISAC_VISAO:-robo}; amb=''
while (($#)); do
  case $1 in
    --config) config=${2:?Informe o YAML}; shift ;;
    --modelo) modelo=${2:?Informe ep30 ou final}; shift ;;
    --sem-llm) llm=0 ;;
    --sem-visao) visao=0 ;;
    --visao-pronta) carregar=0 ;;
    --visao) onde=${2:?Informe pc ou robo}; [[ $onde == pc || $onde == robo ]] || { echo '--visao pc|robo' >&2; exit 2; }; shift ;;
    --ambiente) amb=${2:?Informe o .jsonl}; shift ;;
    *) [[ $1 =~ ^robot[0-9]+$ && -n ${ips[$1]:-} ]] \
         || { echo "Robô ou opção desconhecida: $1 (ips em scripts/robos.sh)" >&2; exit 2; }
       robos+=("$1") ;;
  esac
  shift
done
((${#robos[@]})) || { echo 'Uso: ./scripts/ambiente_lab.sh robot1 [robot2 ...] [opções]' >&2; exit 2; }
marca=$(date +%Y%m%d-%H%M%S)
mkdir -p logs; amb=${amb:-logs/ambiente-$marca.jsonl}; touch "$amb"
falhou=0
SSH=(timeout 30 ssh -o ConnectTimeout=5 -o BatchMode=yes)   # SB2: nada de ssh preso por 17 min (11/12)
no_lab() { docker exec -w /work isac-lab /ros_entrypoint.sh "$@"; }

# passo <passo> <robo|""> <true|false|null> <detalhe> [segundos]: linha no .jsonl e, se terminou, ✅/❌ na tela.
passo() {
  python3 -c 'import json,sys,time; a=sys.argv
print(json.dumps({"t": round(time.time(), 1), "passo": a[1], "robo": a[2] or None, "ok": json.loads(a[3]),
                  "detalhe": a[4], "segundos": int(a[5]) if a[5] else None}, ensure_ascii=False))' \
    "$1" "$2" "$3" "$4" "${5:-}" >> "$amb"
  local rotulo="$1${2:+ $2}"
  case $3 in
    true) printf '✅ %-16s %4ss  %s\n' "$rotulo" "${5:-0}" "$4" ;;
    false) printf '❌ %-16s %4ss  %s\n' "$rotulo" "${5:-0}" "$4" >&2; falhou=1 ;;
  esac
}
fim() {   # fim <pronto> [robôs aprovados...]
  python3 -c 'import json,sys; print(json.dumps({"pronto": sys.argv[1] == "1", "robos": sys.argv[2:]}))' "$@" >> "$amb"
}

# 1. Container do laboratório, ligado só aos robôs listados (o lab.sh já não recria se for o mesmo).
t0=$SECONDS
if saida=$(ISAC_DESTACADO=1 ./scripts/lab.sh "${robos[@]}" 2>&1); then
  passo container '' true "isac-lab para ${robos[*]}" $((SECONDS - t0))
else
  passo container '' false "$saida" $((SECONDS - t0)); fim 0; exit 1
fi

# 1b. ISAC_DESCOBERTA=pc (opcional, a testar com robôs): Discovery Server do PC (ID 0) ligado aos dos robôs.
if [[ $(docker exec isac-lab printenv ISAC_DESCOBERTA 2>/dev/null) == pc ]]; then
  t0=$SECONDS xml=logs/descoberta-pc.xml
  if ! no_lab pgrep -f '[f]ast-discovery-server -i 0' >/dev/null 2>&1; then
    # Prefixo GUID do servidor de ID n, o mesmo que o ROS_DISCOVERY_SERVER usa: 44.53.<n>.5f.45.50.52.4f.53.49.4d.41.
    { echo '<?xml version="1.0" encoding="UTF-8"?>'
      echo '<dds xmlns="http://www.eprosima.com/XMLSchemas/fastRTPS_Profiles"><profiles>'
      echo ' <participant profile_name="servidor_pc" is_default_profile="true"><rtps>'
      echo '  <prefix>44.53.00.5f.45.50.52.4f.53.49.4d.41</prefix>'
      echo '  <builtin><discovery_config><discoveryProtocol>SERVER</discoveryProtocol><discoveryServersList>'
      for par in $(docker exec isac-lab printenv ISAC_FROTA); do
        robo=${par%%=*} ip=${par#*=}
        printf '   <RemoteServer prefix="44.53.%02x.5f.45.50.52.4f.53.49.4d.41"><metatrafficUnicastLocatorList>' "$((10#${robo#robot}))"
        echo "<locator><udpv4><address>$ip</address><port>11811</port></udpv4></locator></metatrafficUnicastLocatorList></RemoteServer>"
      done
      echo '  </discoveryServersList></discovery_config>'
      echo '  <metatrafficUnicastLocatorList><locator><udpv4><address>0.0.0.0</address><port>11811</port></udpv4></locator></metatrafficUnicastLocatorList>'
      echo '  </builtin></rtps></participant></profiles></dds>'; } > "$xml"
    docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c "fastdds discovery -i 0 -x $xml > logs/descoberta-pc.log 2>&1"
    sleep 3
  fi
  if no_lab pgrep -f '[f]ast-discovery-server -i 0' >/dev/null 2>&1; then
    passo descoberta '' true "servidor do PC (ID 0) ligado a $(docker exec isac-lab printenv ISAC_FROTA)" $((SECONDS - t0))
  else
    passo descoberta '' false "servidor do PC não subiu (logs/descoberta-pc.log)" $((SECONDS - t0)); fim 0; exit 1
  fi
fi

# 2. LLM: só sobe se /health não responde.
if ((llm)); then
  t0=$SECONDS
  if ! curl -fsS -m 3 127.0.0.1:8080/health >/dev/null 2>&1; then
    passo llm '' null 'subindo (na 1ª vez baixa o modelo)'
    docker ps -q -f name=^isac-llm$ | grep -q . || ISAC_DESTACADO=1 ./scripts/llm.sh >/dev/null
    for _ in $(seq 300); do curl -fsS -m 2 127.0.0.1:8080/health >/dev/null 2>&1 && break; sleep 2; done
  fi
  if curl -fsS -m 3 127.0.0.1:8080/health >/dev/null 2>&1; then passo llm '' true 'no ar' $((SECONDS - t0))
  else passo llm '' false 'sem /health em 127.0.0.1:8080 (docker logs isac-llm)' $((SECONDS - t0)); fim 0; exit 1; fi
fi

# 2b. Câmera (--visao pc): o driver de fábrica com prévia 640×640 a 10 Hz e profundidade 640×360 a 5 Hz
#     (registro de 18/12, teste A/B 2). A 2,5 m a prévia 250 dava cubo 0,39 e a 640, 0,74; a profundidade barata custa
#     0,73 MB/s e ~35 % de CPU (a cheia, 2,8 MB/s e um núcleo). Nada fica gravado: reiniciar o robô volta ao de fábrica.
#     Os parâmetros i_ valem no próximo start_camera: na doca, o do power_saver no undock; fora dela, o nosso.
#     Os de stereo/left/right só existem com a câmera já iniciada em RGBD (18/12: a 1ª carga aceitou 4 de 8). Por isso:
#     carga, stop/start, 2ª carga, stop; e start de novo só fora da doca (na doca a câmera fica parada, como a fábrica).
#     Um `ros2 param load` por carga, e não 8 `param set`: cada CLI registra um participante no servidor do robô (B6).
camera_pc() {
  local robo=$1 t0=$SECONDS saida
  saida=$(timeout 120 ssh -o ConnectTimeout=5 -o BatchMode=yes "ubuntu@${ips[$robo]}" 'source /etc/turtlebot4/setup.bash
export ROS_SUPER_CLIENT=True; ns=$ROBOT_NAMESPACE
printf "/**:\n  ros__parameters:\n    camera: {i_pipeline_type: RGBD}\n    rgb: {i_preview_width: 640, i_preview_height: 640, i_fps: 10.0}\n    stereo: {i_width: 640, i_height: 360}\n    left: {i_fps: 5.0}\n    right: {i_fps: 5.0}\n" > /tmp/isac_oakd.yaml
carga() { timeout 15 ros2 param load $ns/oakd /tmp/isac_oakd.yaml 2>&1 | grep -c successful; }
camera() { timeout 20 ros2 service call $ns/oakd/$1_camera std_srvs/srv/Trigger "{}" >/dev/null; }
carga >/dev/null; camera stop; camera start; echo "aceitos $(carga)"; camera stop
if [ "$(timeout 8 ros2 topic echo --once --field is_docked $ns/dock_status irobot_create_msgs/msg/DockStatus 2>/dev/null | head -1)" = True ]; then
  echo "na doca: vale no undock"
else
  camera start && echo "fora da doca: câmera reiniciada"
fi' 2>&1)
  if [[ $saida == *'aceitos 8'* ]]; then passo camera "$robo" true "640 + profundidade; ${saida##*$'\n'}" $((SECONDS - t0))
  else passo camera "$robo" false "param load não aceitou os 8 parâmetros: ${saida//$'\n'/ }" $((SECONDS - t0)); return 1; fi
}
if ((visao)) && [[ $onde == pc ]]; then
  pids=(); for robo in "${robos[@]}"; do camera_pc "$robo" & pids+=($!); done
  for pid in "${pids[@]}"; do wait "$pid" || falhou=1; done
fi

# 3. Nav2 de cada robô, em paralelo. No ar e `active`: nada muda (CM5). Launch sem `active`: só ele recomeça (CM6).
#    [x] nos padrões: o pgrep/pkill não casa com a própria linha (memória: pkill sem se matar).
# Pronto = localização ativa (map_server e amcl). A navegação (bt_navigator, costmaps) só ativa depois da pose
# inicial, que o preparar.sh dá na rodada: sem ela o AMCL não publica o frame map (14/12, robot3).
# $2 (epoch): só vale o log escrito depois disso, para não ler o da subida anterior.
# O lifecycle_manager pinta a linha (ESC[34m ESC[1m antes de "Managed"): sem o `.*` o grep nunca casou, e a
# subida dependia do `ros2 lifecycle get`, que perde a resposta na descoberta: 65 a 94 s no passo nav2 (16/12, B9).
ativo() {
  local f; f=$(ls -t logs/lab-"$1"-nav2-*.log 2>/dev/null | head -1)
  [[ -n $f && $(stat -c %Y "$f") -ge ${2:-0} ]] \
    && grep -q 'lifecycle_manager_localization\]: .*Managed nodes are active' "$f" && return 0
  no_lab timeout 20 ros2 lifecycle get "/$1/amcl" 2>/dev/null | grep -q '^active'
}
abortou() {
  local f; f=$(ls -t logs/lab-"$1"-nav2-*.log 2>/dev/null | head -1)
  [[ -n $f && $(stat -c %Y "$f") -ge $2 ]] && grep -q 'lifecycle_manager_localization\]: .*Aborting bringup' "$f"
}
nav2_robo() {
  local robo=$1 t0=$SECONDS log=logs/ambiente-nav2-$1-$marca.log
  if no_lab pgrep -f "[n]av2_lab.launch.py namespace:=/$robo " >/dev/null 2>&1; then
    ativo "$robo" && { passo nav2 "$robo" true 'já no ar e ativo' 0; return 0; }
    # Launch no ar, mas inactive: a resposta do lifecycle se perdeu (erro 2 de 10/12). Retomar antes de recriar.
    retomar "$robo" && ativo "$robo" && { passo nav2 "$robo" true 'retomado (estava inactive)' $((SECONDS - t0)); return 0; }
    # O launch e os nós dele: matar só o launch deixava os nós órfãos, e a nova subida duplicava amcl,
    # map_server e lifecycle_manager com os mesmos nomes (14/12: 3 amcl, 8 lifecycle_manager).
    no_lab pkill -f "[n]av2_lab.launch.py namespace:=/$robo |[_]_ns:=/$robo( |$)" >/dev/null 2>&1
    sleep 3
    no_lab pkill -9 -f "[n]av2_lab.launch.py namespace:=/$robo |[_]_ns:=/$robo( |$)" >/dev/null 2>&1
  fi
  local desde; desde=$(date +%s)
  docker exec -d -w /work -e "ISAC_MISSAO_CONFIG=$config" isac-lab /ros_entrypoint.sh \
    bash -c "bash missao/subir_lab.sh $robo > $log 2>&1"
  passo nav2 "$robo" null "subindo ($log)"
  local proximo=40
  while ((SECONDS - t0 < 120)); do      # SB3: 120 s, o dobro da ativação de 11/12
    sleep 5
    ativo "$robo" "$desde" && { passo nav2 "$robo" true 'localização ativa (a navegação ativa com a pose, na rodada)' $((SECONDS - t0)); return 0; }
    # "Failed to bring up all requested nodes. Aborting bringup" (14/12, PixelLab): o mesmo contorno do preparar.sh.
    # Com o aborto no log, retoma já, sem esperar os 40 s (16/12: abortou aos 7 s e a subida levou 65 s).
    if ((SECONDS - t0 >= proximo)) || { ((proximo == 40)) && abortou "$robo" "$desde"; }; then
      retomar "$robo"; proximo=$((SECONDS - t0 + 30))
    fi
  done
  passo nav2 "$robo" false "localização não ficou active em 120 s ($log)" $((SECONDS - t0)); return 1
}
# Ativa a localização que ficou inactive (sim/retomar_nav2.py, o mesmo do preparar.sh).
retomar() { no_lab timeout 60 python3 sim/retomar_nav2.py "$1" localizacao >/dev/null 2>&1; }

# 4. Visão no robô (--visao robo): modelo na câmera e no_camera.py, cada robô em paralelo.
visao_robo() {
  local robo=$1 ip=${ips[$1]} t0=$SECONDS erro=''
  if "${SSH[@]}" "ubuntu@$ip" 'test "$(pgrep -fc "[v]isao/no_camera.py")" = 2' 2>/dev/null && ((!carregar)); then
    passo visao "$robo" true 'no_camera.py já no ar' 0; return 0
  fi
  passo visao "$robo" null 'implantando'
  if ((carregar)) && ! timeout 300 ./scripts/implantar_visao.sh "$robo" "$modelo" > "logs/ambiente-visao-$robo-$marca.log" 2>&1; then
    erro="implantar_visao.sh falhou ou passou de 300 s (logs/ambiente-visao-$robo-$marca.log)"
  elif ! "${SSH[@]}" "ubuntu@$ip" 'pkill -f "[v]isao/no_camera.py"; sleep 1; cd ~/isac_visao && setsid nohup bash -c "source /etc/turtlebot4/setup.bash && export ROS_SUPER_CLIENT=True && exec python3 visao/no_camera.py --ros-args -r __ns:=/'"$robo"' -p modelo:=\$HOME/isac_visao/'"$modelo"'.json -p horizonte:='"${horizontes[$robo]:-313}"' -p fotos:=\$HOME/isac_visao/fotos" > no_camera.log 2>&1 < /dev/null & sleep 3; pgrep -f "[v]isao/no_camera.py" >/dev/null'; then
    erro="no_camera.py não ficou de pé (ssh ubuntu@$ip tail ~/isac_visao/no_camera.log)"
  fi
  if [[ -n $erro ]]; then passo visao "$robo" false "$erro" $((SECONDS - t0)); return 1; fi
  passo visao "$robo" true 'nó no ar' $((SECONDS - t0))
}

# Nav2 um robô por vez (spec robos-caindo-na-subida, S1): em 17/12, com os 3 subindo juntos e a descoberta pelos
# robôs, o bond de 4 s estourou nos 3 ("map_server was unable to be reached after 4.00s by bond") e nenhum ativou.
# A localização ativa em ~5 a 11 s por robô; em sequência a subida custa uns 20 s a mais. A visão no robô segue em paralelo.
pids=() nav2_ok=()
for robo in "${robos[@]}"; do
  nav2_robo "$robo" && nav2_ok+=("$robo") || falhou=1
done
for robo in "${nav2_ok[@]}"; do
  if ((visao)) && [[ $onde == robo ]]; then visao_robo "$robo" & pids+=($!); fi
done
for pid in "${pids[@]}"; do wait "$pid" || falhou=1; done
((visao)) && [[ $onde == pc ]] && passo visao '' true 'no PC: o visao/no_pc.py sobe com a rodada; nada nos robôs' 0

# 5. Conferência (só leitura). Sem visão no robô, no_camera e camera (oakd/nn/detections, a rede na OAK-D) não
#    reprovam: com --visao pc o driver de fábrica não publica esse tópico, e na doca a câmera fica desligada.
#    O TF do corpo (TF_do_corpo) vale sempre: a visão no PC também precisa dele.
t0=$SECONDS
passo conferir '' null 'odom, dock_status, TF e visão'
cam=(); ((visao)) && [[ $onde == robo ]] && cam=(--camera)   # câmera e no_camera só com a visão no robô
conferencia=$(timeout 180 ./scripts/conferir_robos.sh "${cam[@]}" "${robos[@]}" 2>/dev/null || true)
# QD4: robô sem odom ou dock_status (B6): guarda a evidência de dentro do robô antes de qualquer reinício (só leitura).
# Um ssh por arquivo, cada um com timeout; se falhar, o motivo vai no .jsonl e a subida segue.
coletar_b6() {
  local robo=$1 ip=${ips[$1]} dir="logs/b6-$marca-$1" erro=''
  mkdir -p "$dir"
  "${SSH[@]}" "ubuntu@$ip" 'echo "== uptime"; uptime; echo "== ss -ulpn"; ss -ulpn; echo "== discovery"; journalctl -u discovery -b --no-pager | tail -n 300' \
    > "$dir/robo.txt" 2> "$dir/erro.txt" || erro="robo.txt: $(head -c 120 "$dir/erro.txt")"
  "${SSH[@]}" "ubuntu@$ip" 'curl -sS --max-time 10 http://192.168.186.2/logs-raw' > "$dir/create3.txt" 2>> "$dir/erro.txt" \
    || erro="$erro create3.txt: $(tail -c 120 "$dir/erro.txt")"
  [[ -s $dir/erro.txt ]] || rm -f "$dir/erro.txt"
  if [[ -z $erro ]]; then passo coleta_b6 "$robo" true "salvo em $dir"; else passo coleta_b6 "$robo" false "coleta falhou: $erro"; fi
}

aprovados=(); coletar=()
for robo in "${robos[@]}"; do
  linha=$(grep -m1 "^$robo " <<< "$conferencia" || true)
  itens=$(sed -E 's/^[^ ]+ FALHOU: ?//; s/^[^ ]+ ok$//' <<< "$linha")
  if ((!visao)) || [[ $onde == pc ]]; then itens=$(sed -E 's/no_camera\([^)]*\)//g; s/(^| )camera( |$)/ /g; s/ +/ /g' <<< "$itens"); fi
  itens=$(sed -E 's/^ +| +$//g' <<< "$itens")
  aviso=''; grep -q "^AVISO $robo:" <<< "$conferencia" && aviso=' (aviso: bateria não chegou)'
  if [[ -n $linha && -z ${itens// /} ]]; then aprovados+=("$robo"); passo conferir "$robo" true "ok$aviso" $((SECONDS - t0))
  else passo conferir "$robo" false "${itens:-sem resposta da conferência}" $((SECONDS - t0)); fi
  [[ $itens =~ (odom|dock_status) ]] && coletar+=("$robo")
done
for robo in "${coletar[@]}"; do coletar_b6 "$robo" & done
wait

# Robô reprovado não entra na rodada: o Nav2 dele no PC só carregaria a descoberta (14/12: o do robot3 seguiu
# rodando durante a rodada do robot1). Rodar de novo o subir.sh --lab sobe outra vez.
for robo in "${robos[@]}"; do
  [[ " ${aprovados[*]} " == *" $robo "* ]] && continue
  no_lab pkill -f "[n]av2_lab.launch.py namespace:=/$robo |[_]_ns:=/$robo( |$)" >/dev/null 2>&1 \
    && echo "Nav2 do $robo encerrado no PC (fora da rodada)."
done
if ((${#aprovados[@]})); then fim 1 "${aprovados[@]}"; else fim 0; fi
echo "Registro: $amb"
if ((falhou)); then
  echo "Aprovados: ${aprovados[*]:-nenhum}. Rode de novo o mesmo comando: só o que está ❌ é refeito." >&2
  exit 1
fi
echo "Pronto com ${aprovados[*]}. Agora: ./scripts/rodada.sh '<pedido>'"
