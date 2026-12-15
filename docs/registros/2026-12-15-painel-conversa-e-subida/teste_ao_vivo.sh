#!/usr/bin/env bash
# Teste ao vivo do painel com ROS, sem robôs: conversa não entregue, entregue, rodada nova e nova subida.
set +u
cd /work
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=77 ROS_LOCALHOST_ONLY=1
marca=$(date +%Y%m%d-%H%M%S); amb=logs/ambiente-$marca.jsonl; : > "$amb"
python3 painel/painel.py --robos robot1 --ambiente "$amb" --sem-cameras --sem-llm --sem-visao --porta 8091 > /tmp/painel.log 2>&1 &
PAINEL=$!
for _ in $(seq 30); do curl -fsS -m 1 127.0.0.1:8091 >/dev/null 2>&1 && break; sleep 0.5; done
estado() { timeout 3 curl -sN 127.0.0.1:8091/stream | grep -m1 '"estado"' | sed 's/^data: //'; }
post() { curl -s -X POST -H 'Content-Type: application/json' -d "{\"texto\": \"$1\"}" 127.0.0.1:8091/comando; echo; }
echo '== 1. pedido sem coordenador'; post 'encontre a garrafa'
echo '== 2. coordenador falso ouvindo /missao/comando'
timeout 60 ros2 topic echo /missao/comando std_msgs/msg/String > /tmp/recebidos.txt 2>&1 &
sleep 4; post 'encontre a garrafa'; sleep 1
echo '== 3. registro da rodada 1 e da rodada 2'
r1=logs/missao-$marca-teste1.jsonl
printf '%s\n' '{"t": 0.0, "evento": "comando", "texto": "encontre a garrafa"}' \
  '{"t": 0.1, "evento": "comando_interpretado", "texto": "encontre a garrafa", "intencao": "adicionar", "origem": "codigo"}' \
  '{"t": 0.1, "evento": "resposta", "texto": "Missão iniciada. Alvos: garrafa.", "para": "encontre a garrafa"}' > $r1
sleep 1.5
r2=logs/missao-$marca-teste2.jsonl
printf '%s\n' '{"t": 0.0, "evento": "comando", "texto": "deixa o cubo pra lá"}' \
  '{"t": 0.1, "evento": "comando_interpretado", "texto": "deixa o cubo pra lá", "intencao": "remover", "origem": "llm"}' \
  '{"t": 0.1, "evento": "resposta", "texto": "Removido da busca: cubo.", "para": "deixa o cubo pra lá"}' > $r2
sleep 1.5
echo '== 4. nova subida pelo terminal (ambiente novo, falha do Nav2)'
sleep 1; amb2=logs/ambiente-$(date +%Y%m%d-%H%M%S).jsonl
printf '%s\n' '{"passo": "nav2", "robo": "robot1", "ok": false, "detalhe": "teste: localização não ativou"}' '{"pronto": false, "robos": [], "detalhe": "teste"}' > $amb2
sleep 2
estado > /tmp/estado.json
python3 - <<'PY'
import json
e = json.load(open('/tmp/estado.json'))['estado']
for m in e['chat']:
    print(f"  [{m['de']:8}] {m.get('hora')} {m.get('origem') or ''} {'NAO ENTREGUE ' if m.get('entregue') is False else ''}{'--- ' if m.get('separador') else ''}{m['texto']}")
print('  vivo.ambiente_arquivo =', e['vivo'].get('ambiente_arquivo'))
print('  vivo.ambiente =', e['vivo'].get('ambiente'))
print('  vivo.rodada_texto =', e['vivo'].get('rodada_texto'))
PY
echo '== recebidos pelo coordenador falso:'; grep data /tmp/recebidos.txt
echo '== arquivo da conversa:'; ls logs/painel-conversa-*.jsonl | tail -1 | xargs wc -l
kill -INT $PAINEL; sleep 2; kill -9 $PAINEL 2>/dev/null
rm -f $r1 $r2 "$amb" $amb2
