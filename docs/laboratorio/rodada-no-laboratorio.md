# Rodada no laboratório

Como rodar a missão com os robôs físicos: docas → busca → confirmação → docas. É a mesma missão da simulação ([como rodar na simulação](../guias/como-rodar-simulacao.md)); os comandos de rodada e ensaio estão em [Como rodar no mundo real](../guias/como-rodar-real.md), com `missao/config/lab.yaml`. Muda só o que sobe antes do coordenador.

> **Estado em 10/12/2026: ainda não rodou com robôs.** Os scripts foram conferidos no PC, sem robô (seção [O que já foi conferido](#o-que-já-foi-conferido)). A primeira ida ao laboratório deve seguir a [ordem dos ensaios](#ordem-dos-ensaios) e anotar o primeiro sintoma de cada falha.

## O que roda onde

| Peça | Onde | Quem sobe |
| --- | --- | --- |
| Localização (AMCL) e Nav2 de cada robô | PC, container `isac-lab` | `missao/subir_lab.sh`, com o `/parameter_events` isolado (B1 decidido em 10/12: Nav2 no PC; [rede e docas, seção 6](rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026)) |
| Visão: modelo na OAK-D + `visao/no_camera.py` | Cada robô (câmera e Raspberry) | `scripts/implantar_visao.sh` + o comando que ele imprime, por SSH |
| Coordenador, LLM e um vigia por robô | PC | `scripts/rodada.sh` |
| LLM local | PC, host | `scripts/llm.sh` |

## Antes de começar

- Os três robôs **acoplados**, cada um na sua doca: doca 1 = robot1, 2 = robot2, 3 = robot3 (poses no `lab.yaml`, medidas em 09/12).
- Os IPs em `scripts/robos.sh` conferem com a tela de cada robô (vêm de DHCP).
- O relógio de cada robô igual ao do PC: o `implantar_visao.sh` mostra os dois. Relógio diferente quebra o TF da localização.
- A rede de cada robô e do PC conferida com o [manual, Networking](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html), no modo Discovery Server (recomendação do Victor; pendência B5). Problema de conexão: comece por aqui.
- Nenhum `isac-sim` aberto (`./scripts/descer.sh`): os scripts usam o container que estiver no ar e dão preferência ao `isac-lab`.

## Passo a passo

**1. Container do laboratório com a frota** (terminal 1, no host):

```bash
./scripts/lab.sh robot1 robot2 robot3
```

**2. Localização e Nav2 dos três** (no terminal 1, já dentro do container; fica rodando):

```bash
bash missao/subir_lab.sh robot1 robot2 robot3
```

Em outro terminal (`./scripts/lab.sh robot1 robot2 robot3` de novo abre um segundo shell no mesmo container), confira cada robô: `ros2 lifecycle get /robot2/amcl` e `ros2 lifecycle get /robot2/bt_navigator` devem dar `active [3]`. Os logs ficam em `logs/lab-robotN-*.log`.

**3. Visão em cada robô** (pule no ensaio `--sem-visao`). No host, para cada robô:

```bash
./scripts/implantar_visao.sh robot2 ep30
```

No fim, o script imprime o comando do `no_camera.py` daquele robô, já com o `horizonte` certo. Rode esse comando por SSH no robô e deixe-o rodando. A cor da garrafa vem do pedido da rodada, então o `-p cor:=` pode ficar com qualquer cor.

**4. LLM** (pule com `--sem-llm`), no host: `./scripts/llm.sh`.

**5. A rodada** (terminal 2, no host):

```bash
./scripts/rodada.sh 'Encontre a garrafa vermelha, a bola de vôlei, o cubo mágico e o urso de pelúcia'
```

O que acontece:
1. O `preparar.sh` confere se cada robô está acoplado e dá ao AMCL a pose da doca.
2. Com visão, confere se os três `no_camera.py` publicam em `/missao/observacao`; se faltar algum, para e avisa.
3. Sobe um vigia por robô.
4. Roda o coordenador até os três reacoplarem ou o prazo acabar.

**6. Falar com o sistema durante a rodada** (terminal 3, no host):

```bash
./scripts/falar.sh 'quanto tempo falta?'
./scripts/falar.sh 'robot2, vá até a junção'
./scripts/falar.sh 'robot2, cancele a ordem'
./scripts/falar.sh 'voltem para as docas'
./scripts/falar.sh 'parem todos'
```

Os lugares são os setores do `lab.yaml`: `sala leste`, `sala oeste`, `junção`, `corredor perto`, `corredor meio` e `corredor fundo` (`missao/config/lab-lugares.yaml`). A frase precisa do nome como está: "corredor fundo" funciona, "fundo do corredor" não.

**Parar no meio:** Ctrl+C no terminal da rodada faz o coordenador cancelar as metas, e os robôs param onde estão. Os vigias também encerram, então ninguém volta sozinho: leve os robôs à doca com as mãos ou com o `Dock` perto dela.

## Opções da rodada

| Opção | Para quê |
| --- | --- |
| `--sem-visao` | Ensaio sem câmera: 4 objetos virtuais sorteados no mapa (posições em `logs/alvos-*.json`), "vistos" pela pose do AMCL. Testa navegação, porta, docas e tempos sem depender da visão |
| `--robos 'robot2'` | Só parte da frota. Com um robô só, nenhum objeto é confirmado (a confirmação exige outro robô) |
| `--sem-llm` | Só as regras do código, sem a LLM |
| `--limite 300` | Prazo menor, para um ensaio curto |
| `--config missao/config/lab-docas.yaml` | Outro YAML da missão. Variantes do `lab.yaml` (`base: lab.yaml`): `lab-docas.yaml` busca só na `sala_leste` (`areas_busca`); `lab-sala.yaml`, nas duas salas, sem os pontos 3 e 5 da leste (`excluir_pontos`); `ensaio-1-5.yaml`, um robô sem confirmação (seção `ensaio`). Setores e números dos pontos: `mapas/lab_final_editado-setores.png` |
| `--aguardar` (no lugar do pedido) | Espera o pedido por `./scripts/falar.sh 'encontre …'` |

## Ordem dos ensaios

Cada passo só depois do anterior funcionar. Em cada falha, anote o comando, o robô e o primeiro sintoma.

1. **Um robô, sem visão, sem LLM, prazo curto:**
   ```bash
   ./scripts/rodada.sh 'encontre a bola' --robos robot2 --sem-visao --sem-llm --limite 300
   ```
   Confere: sai da doca, navega, passa pela porta, volta e acopla. Alguém acompanha o robô, pronto para pegá-lo.
   - **Feito em 10/12** com o robot2: saiu, navegou e acoplou, mas bateu várias vezes no pé de uma mesa e foi preciso levantá-lo (o laboratório mudou desde o mapa).
   - **2, à parte (10/12): um robô com visão e LLM numa parte do mapa.** `./scripts/rodada.sh 'Encontre a bola de vôlei' --config missao/config/lab-docas.yaml --robos robot2 --limite 300`. Achou a bola aos 83 s e terminou com `FIM valido=True` ([rede e docas, seção 6](rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026)).
   - **1.5, à parte (10/12):** um robô, com visão e LLM, só na sala leste, acha dois objetos pedidos, ignora dois não pedidos e volta sozinho, sem confirmação por outro robô. Roteiro e comandos em [Ensaio 1.5](ensaio-1-5/README.md); não muda o ensaio 1 nem a configuração do desafio.
2. **Três robôs, sem visão, sem LLM:** a fila de saída, a porta de um por vez e a fila das docas.
3. **Três robôs com visão, sem LLM:** observação, confirmação por outro robô e a posição do objeto no mapa.
4. **A rodada completa, com a LLM.**

## Depois da rodada: os tempos saem do registro

Ninguém precisa cronometrar. Cada rodada grava `logs/missao-<data>.jsonl`, com o instante de cada evento: saída da doca, cada ponto, falhas, porta, retorno e acoplamento. Para o resumo (volta real × estimada, tempo de acoplar, esperas na porta, falhas):

```bash
echo "lab 0 logs/missao-<data>.jsonl" > /tmp/rodada.txt
python3 docs/registros/2026-12-09-gazebo-lab/analisar.py /tmp/rodada.txt
```

Com esses números, ajuste em `lab.yaml` o que hoje é estimativa: `tempo.velocidade` (0,2 m/s), `tempo.acoplar` (40 s) e `tempo.margem` (60 s). Se a volta real for bem menor que a estimada, a velocidade está baixa demais.

**Tempos da subida** (antes da rodada): `python3 scripts/tempos_subida.py --ultimas 3`, lido dos `logs/ambiente-*.jsonl`.

Outros registros da mesma rodada: `logs/missao-rodada-<data>.log` (saída do coordenador), `logs/vigia-robotN-<data>.log` e, no `--sem-visao`, `logs/missao-percepcao-<data>.log`.

## O que já foi conferido

Em 10/12, no PC, sem robôs, no contêiner `isac-tb4:humble`:
- `rodada.sh` no modo laboratório lê o `lab.yaml` e para no `preparar.sh` com a mensagem `Sem /robot1/dock_status: o PC não vê o robot1`. Com `--robos robot2`, para no robot2.
- O `preparar.sh` lê `True` de um `dock_status` publicado de mentira.
- A checagem da visão: sem publicador em `/missao/observacao`, a rodada para com a mensagem que manda subir o `no_camera.py`; com um publicador de mentira, ela passa, sobe o vigia e chega ao coordenador, que para com `Ações de robot2 indisponíveis` (não havia Nav2).
- O `subir_lab.sh` carrega o `lab_final_editado` e o Nav2 fica esperando a odometria do robô, como deve sem robô.
- A percepção simulada sorteia os 4 objetos virtuais no mapa do laboratório.
- Os 159 testes de `missao/` passam.

**Corrigido nessa conferência:** quando o PC ainda não via o `dock_status`, o `preparar.sh` saía em silêncio, sem mensagem e sem tentar de novo. Na simulação o tópico já existia, por isso nunca apareceu. A mesma armadilha (`pipefail` com `set -e` numa atribuição) foi evitada na checagem da visão e na escolha do container.

## O que ainda não foi testado (riscos)

- **A cadeia da visão até o coordenador.** O `no_camera.py` de cada robô publica em `/missao/observacao` pelo Discovery Server, e o coordenador escuta no PC. Já se viu a câmera publicar `visao/deteccoes`, mas nunca uma observação chegar ao coordenador.
- **O Wi-Fi com seis launches no PC** (AMCL e Nav2 de três robôs) e as três câmeras. Em 26/11, o Nav2 no PC saturou o Wi-Fi; depois disso a rede mudou (B1, B2).
- **A CPU do PC** com seis launches, a LLM e o coordenador (I4).
- **Os vigias rodam no PC**, não nos robôs. Eles cobrem a queda do coordenador, mas não a do PC nem a do Wi-Fi (E8).
- **As docas a ~1 m umas das outras:** o infravermelho de uma pode atrapalhar a vizinha (A7).
