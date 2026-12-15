# Roteiro de 15/12: painel na vida real e subida rápida (um robô)

Roteiro do dia, no Git para servir no PC do laboratório. Ao terminar, os resultados vão para um registro em `docs/registros/` e para as pendências; o roteiro fica como histórico.

**Objetivo:** com um robô, sair com números da subida, saber se o servidor de descoberta no PC (`ISAC_DESCOBERTA=pc`) resolve o Nav2 que não planejava em 14/12, e conferir F13, F14 e E18 na vida real.

Robô: `robot1` (192.168.7.6) ou `robot3` (192.168.7.7). Nos comandos, troque `robot1` pelo que for usado. O `robot2` está fora da rede.

## 0. Antes de ligar nada (5 min)

- [ ] Robô na doca, ligado há pelo menos ~5 min (o `stop_camera` depois de religar).
- [ ] O PC que fala com o robô está no **`PixelLab-2.4GHz`** (192.168.7.x). Em 15/12 o notebook estava no `eduroam` e não pingava os robôs.
- [ ] `ping -c 3 192.168.7.6` responde.
- [ ] `git pull` na raiz de Isac. Sem isso, os commits de 15/12 ficam de fora: classificador da LLM, painel com conversa e nova subida, `tempos_subida.py`.
- [ ] Nada do dia anterior no ar: `./scripts/painel.sh --descer`.
- [ ] O painel sobe **sem câmeras** (F12, decidido em 14/12). Não passe `--cameras`.

## 1. Subida como está hoje: medir (10 min)

```bash
./scripts/painel.sh robot1 --visao pc
```

- [ ] **F13, antes de o coordenador subir:** mande "encontre a garrafa" no chat. Esperado:
  - a mensagem aparece como **não entregue**, com o motivo;
  - o texto volta para a caixa.
- [ ] Anote a hora em que a página diz "coordenador esperando o pedido".
- [ ] **Tempos por passo:** em outro terminal, `python3 scripts/tempos_subida.py`. Guarde a saída.
- [ ] Se algum passo der ❌ (**F14**): rode de novo o `./scripts/subir.sh --lab …` que o `painel.sh` sugere, **sem fechar o painel**. Esperado:
  - a página passa a mostrar a nova subida;
  - se ela ficar pronta, a rodada sobe sozinha.

## 2. O robô anda? Comandos na vida real (10 min)

Só se a rodada ficou esperando o pedido. Garrafa ou outro objeto no chão, perto.

- [ ] Pedido: "encontre a garrafa". O robô sai da doca?
- [ ] "robot1, vá até a sala leste" (regra do código: resposta na hora).
- [ ] "robot1, vá para o lab" (passa pela LLM): o robô vai à sala? A resposta diz "coordenador · LLM"?
- [ ] "robot1, vá para o auditório": tem de ser recusado, e o robô não se mexe.
- [ ] "deixa a garrafa pra lá" e depois "procure a garrafa de novo".
- [ ] "robô 1, volta pra base": o robô volta e acopla?
- [ ] **Se o robô não andar** (como em 14/12, `status 6`): anote e passe ao passo 3. É o problema que o passo 3 testa.
- [ ] **E20, o problema grave do ensaio de 15/12:** se o Nav2 recusar ou abortar metas, os pontos saem da busca de todos. Confira `desistidos` e `cobertura` em `./scripts/estado.sh`.
  - `desistidos` subindo rápido, com o robô parado, é o E20 acontecendo no robô real.
  - Anote e guarde o `logs/missao-*.jsonl`: ele é a evidência para a correção.

## 3. Servidor de descoberta no PC (`ISAC_DESCOBERTA=pc`) (15 min)

O `lab.sh` recusa trocar a descoberta com o container no ar, então desça tudo antes:

```bash
./scripts/painel.sh --descer
ISAC_DESCOBERTA=pc ./scripts/painel.sh robot1 --visao pc
python3 scripts/tempos_subida.py --ultimas 2      # compara com a subida do passo 1
```

- [ ] O Nav2 ativou? E em quanto tempo, contra o passo 1?
- [ ] Repita do passo 2 só "robot1, vá até a sala leste" e "robô 1, volta pra base". O robô anda?
- [ ] Erros de descoberta no robô, por minuto, nos dois modos:

  ```bash
  ssh ubuntu@192.168.7.6 "journalctl -u discovery --since '-10 min' | grep -c 'DISCOVERY_DATABASE Error'"
  ```

## 4. Se sobrar tempo

- [ ] **E18, tempo da LLM no PC do laboratório:** só se for o PC do laboratório. Tem de ter a LLM no ar e não precisa do robô:

  ```bash
  docker run --rm --network host -v "$PWD:/repo" -w /repo isac-tb4:humble python3 missao/medir_comandos.py --caminhos novo --conjunto controle
  ```

  Compare a mediana e o máximo com os 2,2 s e 3,2 s do notebook.
- [ ] Descer e subir de novo com o ambiente já pronto (`./scripts/subir.sh --lab robot1 --visao pc` duas vezes): quanto leva a 2ª subida, que só confere?

## 5. Ao terminar

- [ ] "voltem para as docas" e esperar acoplar; depois `./scripts/painel.sh --descer`.
- [ ] Guardar para o registro, de `logs/`:
  - os `ambiente-*.jsonl`;
  - os `missao-*.jsonl`;
  - os `painel-conversa-*.jsonl`;
  - os `painel-rodada-*.log`;
  - os `ambiente-nav2-*.log`.

  As saídas do `tempos_subida.py` também vão para o registro.
